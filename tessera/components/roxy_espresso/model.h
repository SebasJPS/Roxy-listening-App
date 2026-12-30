#pragma once
// What the app sends of the Roxy, read once for the tile and the card, and the few words both say about it.
#include <algorithm>
#include <cmath>
#include <cstring>
#include <string>
#include "roxy_espresso.h"

namespace esphome::roxy_espresso {

using tessera::Font;
using tessera::Hue;
namespace ui = tessera::ui;

enum class Phase : uint8_t { UNKNOWN, OFF, PAUSED, ON, HEATING, READY, BREWING };

struct Model {
  static constexpr int MOST = 64;
  bool chosen = false;     // somebody chose the display entity
  bool answers = false;    // and the integration is there
  Phase phase = Phase::UNKNOWN;
  float heater = NAN, target = NAN, seconds = NAN, pressure = NAN, weight = NAN, goal = NAN, temperature = NAN;
  uint32_t at = 0;
  int points = 0;
  bool curve = false, reference = false, may_rate = false, can_release = false, released = false;
  float now[MOST], good[MOST];
  tessera::Text headline, advice, beans, taste, wait;

  void read(JsonObjectConst data) {
    JsonObjectConst entities = data["entities"], display = entities["display"], a = display["attributes"];
    chosen = !display.isNull() || !data["wait"].isNull();
    wait = tessera::Text(data["wait"] | "");
    answers = !a["phase"].isNull();
    phase = phase_of(a["phase"] | "");
    heater = a["heater"] | NAN, target = a["target"] | NAN;
    seconds = a["seconds"] | NAN, pressure = a["pressure"] | NAN;
    weight = a["weight"] | NAN, goal = a["target_weight"] | NAN;
    temperature = a["temperature"] | NAN;
    at = a["shot_at"] | 0u;
    may_rate = a["may_rate"] | false;
    points = std::clamp(a["points"] | 0, 0, MOST);
    curve = line(a["pressures"], now);
    reference = line(a["good_pressures"], good);
    headline = joined(a["headline"]);
    advice = joined(a["advice"]);
    beans = tessera::Text(a["beans"] | "");
    taste = tessera::Text(entities["taste"]["state"] | "");
    const char *release = entities["release"]["state"] | "";
    released = !strcmp(release, "on");
    can_release = released || !strcmp(release, "off");
  }

  bool brewing() const { return phase == Phase::BREWING; }
  bool heating() const { return phase == Phase::HEATING && std::isfinite(heater) && std::isfinite(target); }
  bool shot() const { return std::isfinite(weight) && std::isfinite(seconds); }
  // From a cold kitchen to the target, so the ring starts near its foot.
  float warmth() const { return std::clamp((heater - 20.0f) / std::max(1.0f, target - 20.0f), 0.0f, 1.0f); }
  // One scale for both lines: an espresso ends under it, and a pressure of 9 is always at the same height.
  float top() const {
    float most = 10;
    for (int i = 0; i < points; ++i)
      for (const float v : {curve ? now[i] : NAN, reference ? good[i] : NAN})
        if (std::isfinite(v)) most = std::max(most, v);
    return most * 1.05f;
  }

 private:
  static Phase phase_of(const char *name) {
    static constexpr struct { const char *name; Phase phase; } ALL[] = {
        {"off", Phase::OFF}, {"paused", Phase::PAUSED}, {"on", Phase::ON},
        {"heating", Phase::HEATING}, {"ready", Phase::READY}, {"brewing", Phase::BREWING}};
    for (const auto &one : ALL)
      if (!strcmp(name, one.name)) return one.phase;
    return Phase::UNKNOWN;
  }
  // A line ends where its shot does: the rest of the time both share stays empty.
  bool line(JsonArrayConst from, float *to) const {
    int n = 0;
    for (JsonVariantConst v : from)
      if (n < points) to[n++] = v | NAN;
    const bool there = n > 1;
    while (n < MOST) to[n++] = NAN;
    return there;
  }
  // A text comes in pieces of 46 bytes: the app cuts each at 48.
  static tessera::Text joined(JsonArrayConst pieces) {
    tessera::Text all;
    for (JsonVariantConst piece : pieces) {
      if (!all.empty()) all += " ";
      all += piece | "";
    }
    return all;
  }
};

// 24.3 with the decimal sign of the screen's language.
inline std::string number(const tessera::Plugin *plugin, float value, int decimals) {
  if (!std::isfinite(value)) return "";
  char raw[16];
  snprintf(raw, sizeof(raw), "%.*f", decimals, double(value));
  std::string text = raw;
  if (const size_t dot = text.find('.'); dot != std::string::npos) text.replace(dot, 1, plugin->text("decimal"));
  return text;
}
inline std::string grams(const tessera::Plugin *p, const Model &m) { return number(p, m.weight, m.brewing() ? 1 : 0) + " g"; }
inline std::string bars(const tessera::Plugin *p, const Model &m) { return number(p, m.pressure, 1) + " bar"; }
inline std::string time(const tessera::Plugin *p, const Model &m) { return number(p, m.seconds, 0) + " s"; }

inline std::string state_word(const tessera::Plugin *plugin, const Model &m, bool brief) {
  switch (m.phase) {
    case Phase::OFF: return plugin->text("off");
    case Phase::PAUSED: return plugin->text(brief ? "paused_short" : "paused");
    case Phase::HEATING: return m.heating() && brief ? number(plugin, m.heater, 0) + " °C" : plugin->text("heating");
    case Phase::READY: return plugin->text("ready");
    case Phase::BREWING: return plugin->text("brewing");
    case Phase::ON: return plugin->text("on");
    default: return "";
  }
}

// Why there is nothing of the Roxy to show; empty when there is.
inline std::string missing(const tessera::Plugin *plugin, const Model &m) {
  if (m.answers) return "";
  if (!m.chosen) return plugin->text("choose");
  return plugin->text(m.wait.empty() ? "not_ready" : "waiting");
}

// The text with its line breaks set, only ever at a space: left to itself LVGL also breaks after a comma, in the middle of "4,2 bar".
// `lines` tells how many it takes, 99 when a word is wider than the line.
inline std::string wrapped(const std::string &text, Font font, int width, int &lines) {
  std::string all, line;
  lines = 1;
  bool breaks = false;
  for (size_t from = 0; from < text.size();) {
    size_t to = text.find(' ', from);
    if (to == std::string::npos) to = text.size();
    const std::string word = text.substr(from, to - from), longer = line.empty() ? word : line + " " + word;
    breaks = breaks || ui::text_width(word, font) > width;
    if (line.empty() || ui::text_width(longer, font) <= width) line = longer;
    else all += line + "\n", line = word, ++lines;
    from = to + 1;
  }
  if (breaks) lines = 99;
  return all + line;
}
inline int lines_of(const std::string &text, Font font, int width) {
  int lines;
  wrapped(text, font, width, lines);
  return lines;
}

// As many whole sentences from the start as fit; empty when not even the first does.
inline std::string whole_sentences(const std::string &text, Font font, int width, int height) {
  size_t end = text.size();
  while ((lines_of(text.substr(0, end), font, width) - 1) * ui::line_height(font) + ui::cap_height(font) > height) {
    const size_t stop = end < 2 ? std::string::npos : text.rfind(". ", end - 2);
    if (stop == std::string::npos) return "";
    end = stop + 1;
  }
  return text.substr(0, end);
}

// Sets a sentence in the largest of the fonts that holds it whole, and returns where it ends.
inline int put_sentence(lv_obj_t *label, const std::string &text, int x, int y, int width, int height,
                        std::initializer_list<Font> fonts) {
  Font face = *(fonts.end() - 1);
  int lines = std::max(1, height / std::max(1, ui::line_height(face)));
  for (const Font f : fonts) {
    const int needs = lines_of(text, f, width);
    if (!ui::covers(text, f) || (needs - 1) * ui::line_height(f) + ui::cap_height(f) > height) continue;
    face = f, lines = needs;
    break;
  }
  // Two lines of a like length: never a lone number under the rest.
  int across = width, count;
  if (lines == 2)
    while (lines_of(text, face, across - ui::px(4)) == 2) across -= ui::px(4);
  const std::string set = wrapped(text, face, across, count);
  ui::set_font(label, face);
  lv_obj_set_size(label, width, lines * ui::line_height(face));
  ui::set_text(label, count == 99 ? text : set);
  return ui::put(label, x, y, width);
}

// The pressure of the shot, and behind it, in grey, the last good one with these beans.
class Curves {
 public:
  void make(lv_obj_t *parent) {
    good_ = ui::graph(parent, Hue::GREY);
    now_ = ui::graph(parent, Hue::BLUE);
  }
  void place(int x, int y, int w, int h) {
    for (auto *part : {good_, now_}) {
      lv_obj_set_pos(part, x, y);
      lv_obj_set_size(part, w, h);
    }
  }
  void show(const Model &m, bool there) {
    ui::show(good_, there && m.reference);
    ui::show(now_, there && m.curve);
    if (!there) return;
    const float top = m.top();
    const size_t n = m.points;
    if (m.reference) ui::set_graph(good_, {m.good, n}, {.low = 0, .high = top, .area = false, .dot = false});
    if (m.curve) ui::set_graph(now_, {m.now, n}, {.low = 0, .high = top, .dot = m.brewing()});
  }

 private:
  lv_obj_t *good_{}, *now_{};
};

}  // namespace esphome::roxy_espresso

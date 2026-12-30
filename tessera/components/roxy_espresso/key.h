#pragma once
// A key whose words can always be read. Copy this file into your plugin and change its namespace.
//   ink_on    the ink that reads on a ground, light or dark, as Tessera chooses the top bar's words on a page a tile took over
//   Key       a word, an icon or both, in the middle of a pill, with air to its ends: the largest font that leaves that air, then the
//             word without its icon, then two lines, then the icon alone. Words never run into the edge, whatever the language.
// popup.cpp shows it.
#include <algorithm>
#include <cmath>
#include <string>
#include "esphome/components/smart_display/plugin_api.h"

namespace esphome::roxy_espresso {

// How light an eye sees a colour, 0 black to 100 white (L*). Half of yellow's numbers are blue's too, and yet white reads on blue alone.
inline float tone(lv_color_t c) {
  const auto part = [](uint8_t v) { const float s = v / 255.0f; return s <= 0.04045f ? s / 12.92f : std::pow((s + 0.055f) / 1.055f, 2.4f); };
  const float y = 0.2126f * part(c.red) + 0.7152f * part(c.green) + 0.0722f * part(c.blue);
  return y <= 0.008856f ? 903.3f * y : 116.0f * std::cbrt(y) - 16.0f;
}
// Light on the colours it stands out on, as on Tessera's own keys; dark on orange, yellow and a pale ground.
inline theme::Role ink_on(lv_color_t ground) { return 100 - tone(ground) >= 36 ? theme::PRESET_INK_LIGHT : theme::PRESET_INK_DARK; }

class Key {
 public:
  lv_obj_t *make(lv_obj_t *parent) {
    key_ = tessera::ui::block(parent, theme::TRACK);
    lv_obj_set_style_radius(key_, LV_RADIUS_CIRCLE, 0);
    tessera::ui::takes_taps(key_);
    icon_ = tessera::ui::label(key_, tessera::Font::ICON_SMALL);
    word_ = tessera::ui::label(key_, tessera::Font::BODY);
    return key_;
  }
  lv_obj_t *part() const { return key_; }
  // Its ground: theme::ACCENT for the main one, theme::TRACK for the others, or ui::pigment(hue). The ink follows. Again in on_theme.
  void fill(lv_color_t ground) {
    lv_obj_set_style_bg_color(key_, ground, 0);
    tessera::ui::set_color(word_, ink_on(ground));
    tessera::ui::set_color(icon_, ink_on(ground));
  }
  void fill(theme::Role ground) { fill(tessera::ui::color(ground)); }
  // False when no form fits: the word is cut with dots, which the bench reports. Give it more room or a shorter word.
  // `most`: the largest font it may take, so the keys of a row share the one that fits the longest of them.
  bool place(int x, int y, int w, int h, const std::string &word, uint32_t icon = 0, tessera::Font most = tessera::Font::BODY_LARGE) {
    namespace ui = tessera::ui;
    using tessera::Font;
    lv_obj_set_pos(key_, x, y);
    lv_obj_set_size(key_, w, h);
    const int air = std::min(h / 4, ui::mm(2)), room = w - 2 * air, gap = ui::mm(1) + ui::px(2);
    const std::string glyph = icon ? ui::icon(icon) : "";
    const int sign = icon ? ui::text_width(glyph, Font::ICON_SMALL) : 0;
    int beside = 0, wide = 0;
    Font font = Font::BODY;
    bool words = false;
    for (const bool with : {true, false})
      for (const Font f : {Font::HEADLINE, Font::BODY_LARGE, Font::BODY}) {
        if (ui::cap_height(f) > ui::cap_height(most)) continue;
        if (words || word.empty() || (with && !icon)) continue;
        const int needs = ui::text_width(word, f) + (with ? sign + gap : 0);
        if (needs <= room) words = true, font = f, wide = needs, beside = with ? sign + gap : 0;
      }
    const std::string lines = words ? "" : in_two(word, room, h);
    const bool two = !lines.empty(), signs = icon && !two && (beside || !words), cut = !words && !two && !signs && !word.empty();
    ui::show(word_, words || two || cut);
    ui::show(icon_, signs);
    if (signs) {
      ui::set_text(icon_, glyph);
      lv_obj_align(icon_, LV_ALIGN_LEFT_MID, words ? (w - wide) / 2 : (w - sign) / 2, 0);
    }
    if (words || two || cut) ui::set_font(word_, words ? font : Font::BODY);
    lv_label_set_long_mode(word_, cut ? LV_LABEL_LONG_MODE_DOTS : LV_LABEL_LONG_MODE_WRAP);
    if (words) {
      lv_obj_set_align(word_, LV_ALIGN_TOP_LEFT);  // it may have stood on two lines before, in the middle
      lv_obj_set_size(word_, LV_SIZE_CONTENT, LV_SIZE_CONTENT);
      ui::set_text(word_, word);
      ui::put(word_, (w - wide) / 2 + beside, (h - ui::cap_height(font)) / 2);
    } else if (two || cut) {
      lv_obj_set_size(word_, two ? LV_SIZE_CONTENT : room, two ? LV_SIZE_CONTENT : ui::line_height(Font::BODY));
      lv_obj_set_style_text_align(word_, LV_TEXT_ALIGN_CENTER, 0);
      ui::set_text(word_, two ? lines : word);
      lv_obj_align(word_, LV_ALIGN_CENTER, 0, 0);
    }
    return !cut;
  }

 private:
  // The word over two lines, broken at the space that leaves the shortest longest line; empty when that does not fit.
  static std::string in_two(const std::string &word, int room, int h) {
    namespace ui = tessera::ui;
    using tessera::Font;
    if (h < 2 * ui::line_height(Font::BODY) + ui::mm(1)) return "";
    std::string lines;
    int best = room + 1;
    for (size_t at = word.find(' '); at != std::string::npos; at = word.find(' ', at + 1)) {
      const std::string first = word.substr(0, at), second = word.substr(at + 1);
      const int wide = std::max(ui::text_width(first, Font::BODY), ui::text_width(second, Font::BODY));
      if (wide < best) best = wide, lines = first + "\n" + second;
    }
    return lines;
  }
  lv_obj_t *key_{}, *word_{}, *icon_{};
};

}  // namespace esphome::roxy_espresso

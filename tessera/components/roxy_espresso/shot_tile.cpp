// The tile. While a shot runs: what is in the cup, over the pressure as it goes. The rest of the day: what to change for the
// next shot, over the last one.
//
//   flat    the state, large, with one quiet line; the curve (or the ring while it heats) at the right
//   tall    name and state on one line, the answer under it, the curve over the full width, its figures on the foot
//   page    the same, the figures on columns
#include "model.h"

namespace esphome::roxy_espresso {

class ShotTile : public tessera::Tile {
 public:
  explicit ShotTile(RoxyEspresso *plugin) : plugin_(plugin) {}

  void create(const tessera::TileContext &c) override {
    w_ = c.width, h_ = c.height, index_ = c.tile;
    title_ = *c.name ? c.name : plugin_->text("roxy");
    taste_ = tessera::Text(c.options["taste"] | "");
    release_ = tessera::Text(c.options["release"] | "");
    tall_ = h_ >= ui::mm(26) || h_ * 10 > w_ * 7;
    page_ = tall_ && h_ >= ui::mm(42) && w_ >= ui::mm(50);
    if (w_ >= ui::mm(75) && page_) quiet_ = Font::BODY_LARGE, fact_ = w_ >= ui::mm(110) ? Font::HEADLINE : Font::BODY_LARGE;
    curves_.make(c.parent);
    ring_ = ui::ring(c.parent, Hue::ORANGE);
    level_ = ui::level(c.parent, Hue::ORANGE);
    name_ = ui::label(c.parent, tall_ ? Font::TITLE : Font::BODY, tall_ ? theme::INK : theme::MUTED);
    state_ = ui::label(c.parent, tall_ ? Font::TITLE : Font::BODY, theme::MUTED);
    value_ = ui::value(c.parent, Font::VALUE);
    words_ = ui::text(c.parent, Font::HEADLINE);
    line_ = ui::label(c.parent, quiet_, theme::MUTED);
    if (!tall_) ui::marquee(line_);
    if (page_)
      for (int i = 0; i < FACTS; ++i) {
        what_[i] = ui::label(c.parent, quiet_, theme::MUTED);
        said_[i] = ui::label(c.parent, fact_);
      }
  }

  void on_state(JsonObjectConst data) override {
    m_.read(data);
    if (tall_) tall();
    else flat();
  }

  void on_tap() override {
    if (!m_.answers) return;
    plugin_->controls = {roomy::plain(taste_), roomy::plain(release_)};
    tessera::open_card(plugin_->plugin_id(), "shot", "", index_);
  }

 private:
  static constexpr int FACTS = 4;

  void flat() {
    const bool roomy = h_ >= ui::mm(10);
    const std::string gone = missing(plugin_, m_);
    const bool wide = w_ >= ui::mm(40), ring = gone.empty() && wide && m_.heating(), curve = gone.empty() && wide && !ring && m_.curve;
    const int gap = ui::mm(3), text = ring ? w_ - h_ - gap : curve ? w_ * (w_ > 3 * h_ ? 42 : 50) / 100 : w_;
    curves_.show(m_, curve);
    if (curve) curves_.place(text + gap, 0, w_ - text - gap, h_);
    ui::show(ring_, ring);
    if (ring) {
      lv_obj_set_size(ring_, h_, h_);
      lv_obj_set_pos(ring_, w_ - h_, 0);
      ui::set_ring(ring_, m_.warmth());
    }
    ui::show(level_, false);
    ui::show(state_, false);
    ui::set_text(name_, roomy::plain(title_));
    ui::put(name_, 0, 0, text);
    const std::string quiet = gone.empty() ? quiet_line() : "";
    ui::show(line_, roomy && !quiet.empty());
    int foot = h_;
    if (roomy && !quiet.empty()) {
      ui::set_text(line_, quiet);
      ui::put(line_, 0, ui::FOOT, text);
      foot -= ui::cap_height(quiet_) + ui::mm(2);
    }
    const int top = ui::cap_height(Font::BODY) + (roomy ? ui::mm(2) : ui::px(8));
    const auto [figure, unit] = figure_of();
    const bool counts = gone.empty() && !figure.empty();
    ui::show(value_, counts);
    ui::show(words_, !counts);
    if (counts) {
      const Font face = ui::fit(figure, text, foot - top, unit);
      ui::set_value_font(value_, face);
      ui::set_value(value_, figure, unit);
      ui::put(value_, 0, foot - ui::cap_height(face));
    } else {
      const std::string said = gone.empty() ? state_word(plugin_, m_, false) : gone;
      const int end = put_sentence(words_, said, 0, top, text, foot - top, {Font::VALUE, Font::HEADLINE, Font::TITLE, Font::BODY});
      if (foot > end) ui::put(words_, 0, top + foot - end, text);
    }
  }

  void tall() {
    const std::string gone = missing(plugin_, m_);
    const auto [figure, unit] = figure_of();
    const bool counts = gone.empty() && !figure.empty(), heats = gone.empty() && m_.heating();
    const std::string state = !gone.empty() || heats ? "" : m_.brewing() ? time(plugin_, m_) : state_word(plugin_, m_, w_ < ui::mm(45));
    const int beside = state.empty() ? 0 : ui::text_width(state, Font::TITLE) + 1;
    ui::set_text(name_, roomy::plain(title_));
    int y = ui::put(name_, 0, 0, std::max(ui::mm(6), w_ - beside - (beside ? ui::mm(2) : 0)));
    ui::show(state_, beside);
    ui::set_text(state_, state);
    ui::set_tone(state_, m_.phase == Phase::READY ? tessera::Tone::GOOD : tessera::Tone::NORMAL, theme::MUTED);
    ui::put(state_, w_ - beside, 0, beside);

    bool curve = gone.empty() && !heats && m_.curve;
    const bool facts = page_ && curve;
    int foot = h_;
    if (facts) foot = place_facts() - ui::mm(4);
    if (page_)
      for (int i = 0; i < FACTS; ++i) ui::show(what_[i], facts), ui::show(said_[i], facts);
    const std::string quiet = !gone.empty() || facts ? "" : quiet_line();
    ui::show(line_, !quiet.empty());
    if (!quiet.empty()) {
      ui::set_text(line_, quiet);
      ui::put(line_, 0, ui::FOOT, w_);
      foot -= ui::cap_height(quiet_) + ui::mm(3);
    }
    ui::show(ring_, false);
    ui::show(level_, heats);
    if (heats) {
      const int thick = std::max(ui::mm(2), h_ / 18);
      foot -= thick;
      lv_obj_set_pos(level_, 0, foot);
      lv_obj_set_size(level_, w_, thick);
      ui::set_level(level_, m_.warmth());
      foot -= ui::mm(4);
    }

    y += ui::mm(3);
    curve = curve && foot - y >= ui::mm(12);  // lower than that a curve is only a stroke
    const int room = curve ? (foot - y) * 42 / 100 : foot - y;
    ui::show(value_, counts);
    ui::show(words_, !counts);
    if (counts) {
      const Font face = ui::fit(figure, heats ? w_ : w_ * 3 / 4, room, unit);
      ui::set_value_font(value_, face);
      ui::set_value(value_, figure, unit);
      y = ui::put(value_, 0, heats ? foot - ui::cap_height(face) : y);
    } else {
      const std::string said = !gone.empty() ? gone : m_.headline.empty() ? plugin_->text("no_shot") : roomy::plain(m_.headline);
      y = put_sentence(words_, said, 0, y, w_, room, {Font::VALUE, Font::HEADLINE, Font::TITLE, Font::BODY_LARGE, Font::BODY});
    }
    curves_.show(m_, curve);
    if (curve) curves_.place(0, y + ui::mm(3), w_, foot - y - ui::mm(3));
  }

  // The number that is the answer right now, with its unit; empty when a word says it.
  std::pair<std::string, std::string> figure_of() const {
    if (m_.brewing()) return {number(plugin_, m_.weight, 1), "g"};
    if (m_.heating()) return {number(plugin_, m_.heater, 0), "°C"};
    return {};
  }

  std::string quiet_line() const {
    if (m_.brewing()) {
      const std::string pressure = bars(plugin_, m_);
      if (!tall_) return time(plugin_, m_) + " · " + pressure;
      return tessera::fill(plugin_->text("of_target"), "g", number(plugin_, m_.goal, 0)) + " · " + pressure;
    }
    if (m_.heating()) return tessera::fill(plugin_->text("heating_to"), "t", number(plugin_, m_.target, 0));
    if (!tall_) return roomy::plain(m_.headline);
    if (!m_.shot()) return roomy::plain(m_.beans);
    std::string all = grams(plugin_, m_) + " · " + time(plugin_, m_) + " · " + bars(plugin_, m_);
    return ui::text_width(all, quiet_) <= w_ ? all : grams(plugin_, m_) + " · " + time(plugin_, m_);
  }

  // Four figures on the foot; returns where they start.
  int place_facts() {
    const bool live = m_.brewing();
    const std::string goal = number(plugin_, m_.goal, 0) + " g", temperature = number(plugin_, m_.temperature, 0) + " °C";
    const std::string values[FACTS] = {live ? goal : grams(plugin_, m_), time(plugin_, m_), bars(plugin_, m_), temperature};
    const char *const names[FACTS] = {live ? "goal" : "weight", "time", "pressure", "temperature"};
    const int high = ui::cap_height(fact_), top = h_ - high - ui::mm(1) - ui::px(5) - ui::cap_height(quiet_);
    for (int i = 0; i < FACTS; ++i) {
      const int x = w_ * i / FACTS, wide = w_ / FACTS - ui::mm(1);
      ui::set_text(what_[i], plugin_->text(names[i]));
      ui::set_text(said_[i], values[i]);
      ui::put(what_[i], x, top, wide);
      ui::put(said_[i], x, h_ - high, wide);
    }
    return top;
  }

  RoxyEspresso *plugin_;
  Model m_;
  tessera::Text title_, taste_, release_;
  int w_ = 0, h_ = 0, index_ = -1;
  bool tall_ = false, page_ = false;
  Font quiet_ = Font::BODY, fact_ = Font::BODY_LARGE;
  Curves curves_;
  lv_obj_t *ring_{}, *level_{}, *name_{}, *state_{}, *value_{}, *words_{}, *line_{}, *what_[FACTS]{}, *said_[FACTS]{};
};

tessera::Tile *shot_tile(RoxyEspresso *plugin) { return new ShotTile(plugin); }

}  // namespace esphome::roxy_espresso

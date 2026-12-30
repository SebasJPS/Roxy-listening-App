// The window a tap opens: the whole advice, the curve, and two keys. "Rate it" turns the window into the tastes; choosing one
// turns it back, and the advice answers.
//
// The advice ends at a whole sentence when it is long; a tap on it gives it the curve's place, one more gives that back.
//
//   standing or square   the answer, why, the curve, the keys
//   low and wide         the words and the keys at the left, the curve at the right
#include "key.h"
#include "model.h"

namespace esphome::roxy_espresso {

// As the integration calls them, the most common first.
static constexpr const char *TASTES[] = {"good", "sour", "bitter", "watery", "strong", "burnt",
                                         "sour_and_bitter", "sour_and_watery", "dry", "salty", "flat"};
static constexpr int TASTE_COUNT = sizeof(TASTES) / sizeof(TASTES[0]);

class ShotCard : public tessera::Card {
 public:
  explicit ShotCard(RoxyEspresso *plugin) : plugin_(plugin), controls_(plugin->controls) {}

  void open(const tessera::CardContext &c) override {
    w_ = c.width, h_ = c.height;
    curves_.make(c.parent);
    value_ = ui::value(c.parent, Font::VALUE);
    words_ = ui::text(c.parent, Font::HEADLINE);
    why_ = ui::text(c.parent, Font::BODY, theme::MUTED);
    line_ = ui::label(c.parent, Font::BODY, theme::MUTED);
    rate_.make(c.parent);
    release_.make(c.parent);
    for (auto &key : tastes_) key.make(c.parent);
  }

  void on_state(JsonObjectConst data) override {
    m_.read(data);
    if (m_.brewing()) open_ = false;
    // A refresh can skip the brewing phase. Never transfer an open choice to the next shot.
    if (rating_id_ != m_.shot_id || !can_rate()) rating_id_ = 0;
    paint();
  }
  void on_theme() override { paint(); }

  bool on_back() override {
    if (!rating_id_) return false;
    rating_id_ = 0;
    paint();
    return true;
  }

  void on_tap() override {
    const bool open = open_;
    open_ = false;
    if (rating_id_) {
      for (int i = 0; i < TASTE_COUNT; ++i)
        if (hit(tastes_[i])) {
          const bool again = roomy::plain(m_.taste) == TASTES[i];  // the same once more takes it back
          JsonDocument fields;
          fields["shot_id"] = rating_id_;
          fields["taste"] = again ? "unrated" : TASTES[i];
          tessera::action("roxy.rate_shot", controls_.taste, fields);
          rating_id_ = 0;
          paint();
          return;
        }
      return;
    }
    if (can_rate() && hit(rate_)) {
      rating_id_ = m_.shot_id;
      paint();
    } else if (m_.can_release && hit(release_)) {
      tessera::wish(controls_.release, tessera::Wish::ON_OFF, m_.released ? "off" : "on");
    } else if (open || cut_) {
      open_ = !open;
      paint();
    }
  }

 private:
  bool can_rate() const { return m_.shot_id && !m_.taste.empty() && !controls_.taste.empty(); }

  static bool hit(const Key &key) {
    lv_obj_t *part = key.part();
    if (lv_obj_has_flag(part, LV_OBJ_FLAG_HIDDEN)) return false;
    const tessera::Point at = tessera::tap_point();
    const int x = at.x - lv_obj_get_x(part), y = at.y - lv_obj_get_y(part);
    return x >= 0 && y >= 0 && x < lv_obj_get_width(part) && y < lv_obj_get_height(part);
  }

  void paint() {
    for (auto &key : tastes_) ui::show(key.part(), rating_id_ != 0);
    if (rating_id_) {
      for (auto *part : {value_, words_, why_, line_, rate_.part(), release_.part()}) ui::show(part, false);
      curves_.show(m_, false);
      choices();
    } else {
      result();
    }
  }

  void choices() {
    const int gap = ui::mm(2), least = ui::mm(9);
    int columns = 2;
    while (columns < 4 && (h_ + gap) / rows(columns) - gap < least) ++columns;
    const int wide = (w_ - (columns - 1) * gap) / columns;
    const int high = std::min(ui::mm(14), (h_ + gap) / rows(columns) - gap);
    const std::string chosen = roomy::plain(m_.taste);
    for (int i = 0; i < TASTE_COUNT; ++i) {
      tastes_[i].fill(chosen == TASTES[i] ? theme::ACCENT : theme::TRACK);
      tastes_[i].place(i % columns * (wide + gap), i / columns * (high + gap), wide, high, plugin_->text(TASTES[i]), 0, Font::BODY);
    }
  }
  static int rows(int columns) { return (TASTE_COUNT + columns - 1) / columns; }

  void result() {
    const std::string gone = missing(plugin_, m_);
    const bool there = gone.empty(), live = there && m_.brewing(), curve = there && m_.curve && !open_, beside = curve && w_ * 2 > h_ * 3;
    const int left = beside ? w_ * 54 / 100 : w_, x = beside ? left + ui::mm(6) : 0;
    int foot = keys(there, left);

    ui::show(value_, live);
    ui::show(words_, !live);
    int y = 0;
    if (live) {
      const std::string weight = number(plugin_, m_.weight, 1);
      const Font face = ui::fit(weight, left * 3 / 4, h_ / 4, "g");
      ui::set_value_font(value_, face);
      ui::set_value(value_, weight, "g");
      y = ui::put(value_, 0, 0);
    } else {
      const std::string said = !there ? gone : m_.headline.empty() ? plugin_->text("no_shot") : roomy::plain(m_.headline);
      y = put_sentence(words_, said, 0, 0, left, h_ / 4, {Font::HEADLINE, Font::TITLE, Font::BODY_LARGE, Font::BODY});
    }

    const std::string figures = there ? figures_line(live, left) : "";
    ui::show(line_, !figures.empty());
    ui::set_text(line_, figures);
    if (!figures.empty()) y = ui::put(line_, 0, y + ui::mm(2) + ui::px(2), left);

    // Why: the curve keeps a third of a standing window, and what is left holds whole sentences.
    const std::string why = there && !live ? roomy::plain(m_.advice) : "";
    const int room = foot - y - ui::mm(3) - (curve && !beside ? std::max(ui::mm(12), h_ * 30 / 100) + ui::mm(3) : 0);
    const std::string told = why.empty() ? "" : whole_sentences(why, Font::BODY, left, room);
    cut_ = told.size() < why.size();
    ui::show(why_, !told.empty());
    if (!told.empty()) y = put_sentence(why_, told, 0, y + ui::mm(3), left, room, {Font::BODY_LARGE, Font::BODY});

    curves_.show(m_, curve);
    if (curve) {
      const int top = beside ? 0 : y + ui::mm(4);
      curves_.place(x, top, w_ - x, (beside ? h_ : foot) - top);
    }
  }

  std::string figures_line(bool live, int width) const {
    if (live) {
      const std::string goal = tessera::fill(plugin_->text("of_target"), "g", number(plugin_, m_.goal, 0));
      return goal + " · " + time(plugin_, m_) + " · " + bars(plugin_, m_);
    }
    if (!m_.shot()) return roomy::plain(m_.beans);
    const std::string shot = grams(plugin_, m_) + " · " + time(plugin_, m_) + " · " + bars(plugin_, m_);
    const std::string whole = shot + " · " + roomy::plain(m_.beans);
    return ui::text_width(whole, Font::BODY) <= width ? whole : shot;
  }

  // The keys on the foot; returns how far the rest may go.
  int keys(bool there, int width) {
    const bool rate = there && can_rate(), release = there && m_.can_release && !m_.brewing();
    ui::show(rate_.part(), rate);
    ui::show(release_.part(), release);
    if (!rate && !release) return h_;
    const int high = std::max(ui::mm(9), ui::line_height(Font::BODY_LARGE) + ui::mm(2)), gap = ui::mm(2), y = h_ - high;
    const int wide = rate && release ? (width - gap) / 2 : width;
    if (release) {
      release_.fill(theme::TRACK);
      release_.place(0, y, wide, high, plugin_->text(m_.released ? "resume" : "release"), 0, Font::BODY);
    }
    if (rate) {
      const std::string taste = roomy::plain(m_.taste);
      const bool rated = std::any_of(std::begin(TASTES), std::end(TASTES), [&](const char *t) { return taste == t; });
      rate_.fill(rated ? theme::TRACK : theme::ACCENT);
      rate_.place(release ? width - wide : 0, y, wide, high, plugin_->text(rated ? taste.c_str() : "rate"), 0, Font::BODY);
    }
    return y - ui::mm(4);
  }

  RoxyEspresso *plugin_;
  Controls controls_;
  Model m_;
  int w_ = 0, h_ = 0;
  uint32_t rating_id_ = 0;
  bool open_ = false, cut_ = false;
  Curves curves_;
  Key rate_, release_, tastes_[TASTE_COUNT];
  lv_obj_t *value_{}, *words_{}, *why_{}, *line_{};
};

tessera::Card *shot_card(RoxyEspresso *plugin) { return new ShotCard(plugin); }

}  // namespace esphome::roxy_espresso

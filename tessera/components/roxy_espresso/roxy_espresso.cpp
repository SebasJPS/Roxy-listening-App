#include "roxy_espresso.h"

namespace esphome::roxy_espresso {

void RoxyEspresso::setup() {
  add_tile("shot", [this]() { return shot_tile(this); });
  add_card("shot", [this]() { return shot_card(this); });
}

}  // namespace esphome::roxy_espresso

#pragma once
#include <string>
#include "esphome/core/component.h"
#include "esphome/components/smart_display/plugin_api.h"

namespace esphome::roxy_espresso {

// The entities a card acts on. Its data says how they stand, not what they are called.
struct Controls {
  std::string taste, release;
};

class RoxyEspresso : public Component, public tessera::Plugin {
 public:
  void setup() override;
  float get_setup_priority() const override { return setup_priority::DATA; }
  // Written by the tile whose tap opens the card, right before it does.
  Controls controls;
};

tessera::Tile *shot_tile(RoxyEspresso *plugin);  // shot_tile.cpp
tessera::Card *shot_card(RoxyEspresso *plugin);  // shot_card.cpp

}  // namespace esphome::roxy_espresso

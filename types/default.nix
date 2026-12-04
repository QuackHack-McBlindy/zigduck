{ 
  lib,
  ...
} : {
  roomType              = import ./room.nix              { inherit lib; };
  automationActionType  = import ./automation-action.nix { inherit lib; };
  conditionType         = import ./condition.nix         { inherit lib; };
  conditionToJson       = import ./condition-to-json.nix { inherit lib; };
  deviceStateChangedType = import ./device-state-changed.nix { inherit lib; };
  dimmerActionType      = import ./dimmer-action.nix      { inherit lib; };
  statusCardType        = import ./status-card.nix        { inherit lib; };
  scraperType           = import ./scraper.nix            { inherit lib; };
  scraperToJson         = import ./scraper-to-json.nix    { inherit lib; };
}

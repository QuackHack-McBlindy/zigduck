{
  self,
  lib,
  config,
  pkgs,
  de,
  ...
}:
let

in {
  yo.scripts.joke = {
    voice = lib.mkIf (lib.elem "de" config.house.languages) {
      sentences = [
        "[bitte] (erzähl|hör|sag) [einen] [lustigen] Witz"
        "(bring|mach) mich [zum] (Lachen|Lächeln)"
      ];
    };

  };}

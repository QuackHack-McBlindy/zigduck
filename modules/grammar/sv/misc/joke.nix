{
  self,
  lib,
  config,
  pkgs,
  sv,
  ...
} : let

in {
  yo.scripts.joke = {
    voice =  lib.mkIf (lib.elem "sv" config.house.languages) {
      sentences = [
        "[få] (berätta|höra|säg) [ett] [roligt] skämt"
        "(gör|få) mig [att] (skratta|glad)"
      ];
    };
  
  };}

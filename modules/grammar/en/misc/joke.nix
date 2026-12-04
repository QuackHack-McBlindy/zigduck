{
  self,
  lib,
  config,
  pkgs,
  en,
  ...
}:
let

in {
  yo.scripts.joke = {
    voice = lib.mkIf (lib.elem "en" config.house.languages) {
      sentences = [
        "[please] (tell|hear|say) [a] [funny] joke"
        "(make|get) me [to] (laugh|happy)"
      ];
    };
    
  };}

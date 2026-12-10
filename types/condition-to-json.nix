{ 
  lib,
  ...
} : c:
  let
    stripNulls = lib.filterAttrs
      (k: v: !(v == null) && !(v == []) && !(k == "invert" && v == false));
    walk = v:
      if builtins.isAttrs v then stripNulls (lib.mapAttrs (_: walk) v)
      else if builtins.isList v then map walk v
      else v;
  in
  stripNulls (lib.mapAttrs (_: walk) c)

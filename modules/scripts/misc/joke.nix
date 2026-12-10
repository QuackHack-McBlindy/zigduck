{
  lib,
  config,
  pkgs,
  allowFrom,
  ...
} : let
  languages = builtins.toJSON config.house.languages;
in {
  yo.scripts.joke = {
    description = "Duck says s funny joke.";
    category = "Misc";
    logLevel = "INFO";
    code = ''
      LANGUAGES='${languages}'      
 
      if [ -z "$JOKE" ]; then
        JOKE=$(curl -fsS \
          'https://v2.jokeapi.dev/joke/Any?type=single&blacklistFlags=racist,sexist' \
          | jq -er '.joke // empty') || {
            echo "Duck couldn't find a joke today :("
            exit 1
          }
      fi
      
      LANGUAGES='${languages}'
      
      for LANG in $(echo "$LANGUAGES" | jq -r '.[]'); do
        TRANSLATED=$(curl -fsSG \
          'https://api.mymemory.translated.net/get' \
          --data-urlencode "q=$JOKE" \
          --data-urlencode "langpair=en|$LANG" \
          | jq -er '.responseData.translatedText // empty') || TRANSLATED=""
      
        [ -n "$TRANSLATED" ] || TRANSLATED="$JOKE"
      
        yo say --text "$TRANSLATED"
        echo "$TRANSLATED"
      done
    '';

  };}

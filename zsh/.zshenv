export ZDOTDIR="$HOME/.config/zsh"
if [[ -r "$HOME/.config/environment.d/60-home-paths.conf" ]]; then
    source "$HOME/.config/environment.d/60-home-paths.conf"
    export W3M_DIR DISTCC_DIR NPM_CONFIG_CACHE CLAUDE_CONFIG_DIR GROK_HOME IDF_TOOLS_PATH
fi
export CODEX_HOME

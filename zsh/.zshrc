PROMPT='%1~ $ '
 
# plugins
ZSH_PLUGINS="$HOME/.config/zsh/plugins"
source "$ZSH_PLUGINS/zsh-autosuggestions/zsh-autosuggestions.zsh"
source "$ZSH_PLUGINS/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh"

# history
HISTFILE="$HOME/.local/state/zsh_history"
HISTSIZE=10000
SAVEHIST=10000
setopt appendhistory sharehistory hist_ignore_dups

# completion
autoload -Uz compinit && compinit -d "$HOME/.cache/zcompdump"
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Z}'

# env
export NO_AT_BRIDGE=1
export EDITOR=nvim VISUAL=nvim
export LANG="en_US.UTF-8"
export GOPATH="$HOME/.local/share/go"
export CARGO_HOME="$HOME/.local/share/cargo"
export DENO_DIR="$HOME/.local/share/deno"
export PATH="$DENO_DIR/bin:$HOME/.local/bin:$CARGO_HOME/bin:$PATH"

# aliases
alias airpods='bluetoothctl connect F0:04:E1:D6:E5:01'
alias restart-bluetooth='sudo modprobe -r hci_bcm4377 && sudo modprobe hci_bcm4377'
alias sudo='sudo -S'
alias print='lp -d Brother_MFC-L3780CDW -o sides=two-sided-long-edge'
alias :q='exit'
alias ka='killall'
alias irssi='irssi --home=$HOME/.config/irssi'
alias emerge-server='sudo env FEATURES=distcc DISTCC_HOSTS=100.70.176.48/8,lzo DISTCC_FALLBACK=1 MAKEOPTS=-j8 emerge'
alias emerge-hybrid='sudo env FEATURES=distcc DISTCC_FALLBACK=1 MAKEOPTS=-j15 emerge'
alias emerge-local='sudo env FEATURES=-distcc MAKEOPTS=-j7 emerge'

export KSRC=/usr/src/fairydust/src
export KBUILD=/usr/src/fairydust/build

alias ksrc='cd "$KSRC"'
alias kconfig='make -C "$KSRC" O="$KBUILD" menuconfig'
alias kversion='make -s -C "$KSRC" O="$KBUILD" kernelrelease'

kbuild() {
    DISTCC_HOSTS="100.70.176.48/8,lzo --localslots_cpp=4" \
    DISTCC_FALLBACK=0 \
    make -C "$KSRC" O="$KBUILD" \
        CC="distcc aarch64-unknown-linux-gnu-gcc" \
        HOSTCC=gcc \
        -j10 Image modules dtbs
}

export DISTCC_FALLBACK=0

# Flick USB provisioning. Linux networking remains available via /usr/bin/bridge.
bridge() {
  case "$1" in
    --status|--no-backup|--help|-h) "$HOME/.local/bin/flick-board" "$@" ;;
    link|fdb|mdb|mst|vlan|vni|monitor|help|-*) /usr/bin/bridge "$@" ;;
    *) "$HOME/.local/bin/flick-board" "$@" ;;
  esac
}

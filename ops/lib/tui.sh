# shellcheck shell=bash
# Selection lists for the interactive menu: arrow keys in plain bash (4.4+),
# without extra packages. Terminals that cannot do this get a numbered list.

tui_available() {
    [ -t 0 ] && [ -t 2 ] || return 1
    [ "${JFCTL_PLAIN:-0}" != 1 ] || return 1
    case ${TERM:-dumb} in dumb|unknown) return 1 ;; esac
    have stty
}

# choose TITLE HEADER START ITEM… -> index in CHOICE; status 1 = back.
# HEADER is the column heading of a table ("" = none).
choose() {
    CHOICE=0
    [ $# -gt 3 ] || return 1
    if tui_available; then _tui_choose "$@"; else _plain_choose "$@"; fi
}

# ask_choice VAR "Frage" "wert|Beschreibung"… -> like ask, as a selection list.
# Keeps the current value without a terminal; status 1 = cancelled.
ask_choice() {
    local var=$1 question=$2 start=0 i; shift 2
    local -a values=() labels=()
    if [ "$JF_NONINTERACTIVE" = 1 ] || [ ! -t 0 ]; then return 0; fi
    for i in "$@"; do
        [ "${i%%|*}" != "${!var:-}" ] || start=${#values[@]}
        values+=("${i%%|*}") labels+=("${i#*|}")
    done
    choose "$question" "" "$start" "${labels[@]}" || return 1
    printf -v "$var" '%s' "${values[CHOICE]}"
    printf '%s: %s\n' "$question" "${labels[CHOICE]}"
}

_plain_choose() {
    local title=$1 header=$2 answer i; shift 3
    local -a items=("$@")
    while true; do
        printf '\n%s\n\n' "$title"
        [ -z "$header" ] || printf '      %s\n' "$header"
        for i in "${!items[@]}"; do printf '%4d) %s\n' $((i + 1)) "${items[i]}"; done
        printf '   q) Zurück\n\nAuswahl: '
        IFS= read -r answer || return 1
        case $answer in q|Q) return 1 ;; esac
        if [[ $answer =~ ^[1-9][0-9]{0,5}$ ]] && [ "$answer" -le "${#items[@]}" ]; then
            CHOICE=$((answer - 1)); return 0
        fi
        echo "Unbekannte Auswahl"
    done
}

_tui_open() {
    _TUI_STTY=$(stty -g 2>/dev/null) || _TUI_STTY=""
    trap '_tui_close; exit 130' INT
    trap '_tui_close; exit 143' TERM HUP
    # Suspending would leave the shell on the alternate screen.
    stty -echo susp undef 2>/dev/null || true
    printf '\033[?1049h\033[?25l' >&2
}

_tui_close() {
    printf '\033[0m\033[?25h\033[?1049l' >&2
    [ -z "$_TUI_STTY" ] || stty "$_TUI_STTY" 2>/dev/null || true
    trap - INT TERM HUP
}

_tui_size() { # sets _ROWS and _COLS; serial consoles report 0 0
    local size
    size=$(stty size 2>/dev/null) || size=""
    [[ $size =~ ^[0-9]+\ [0-9]+$ ]] || size="0 0"
    _ROWS=${size% *} _COLS=${size#* }
    [ "$_ROWS" -gt 0 ] || _ROWS=24
    [ "$_COLS" -gt 0 ] || _COLS=80
}

_tui_key() { # sets _KEY ("" = nothing pressed); status 1 = end of input
    local char seq="" rc=0
    _KEY=""
    IFS= read -rsn1 -t 1 char || rc=$?
    [ "$rc" -le 128 ] || return 0
    [ "$rc" -eq 0 ] || return 1
    case $char in
        '') _KEY=enter; return 0 ;;
        $'\177'|$'\b'|q|Q) _KEY=back; return 0 ;;
        k) _KEY=up; return 0 ;;
        j) _KEY=down; return 0 ;;
        $'\033') ;;
        *) return 0 ;;
    esac
    # Escape alone means back, otherwise read the sequence to its final byte.
    IFS= read -rsn1 -t 0.1 char || { _KEY=back; return 0; }
    case $char in '['|O) ;; *) return 0 ;; esac
    while IFS= read -rsn1 -t 0.1 char; do
        seq+=$char
        case $char in [A-Za-z~]) break ;; esac
    done
    case $seq in
        A) _KEY=up ;;
        B) _KEY=down ;;
        C) _KEY=enter ;;
        D) _KEY=back ;;
        H|1~|7~) _KEY=home ;;
        F|4~|8~) _KEY=end ;;
        5~) _KEY=pageup ;;
        6~) _KEY=pagedown ;;
    esac
}

_tui_frame() { # title header current top page item… -> _FRAME
    local title=$1 header=$2 current=$3 top=$4 page=$5 eol=$'\033[K\r\n' line pad i color; shift 5
    local c_title='1' c_header='' c_select='7' c_footer='' c_off=$'\033[0m'
    if [ "$_TUI_COLOR" = 1 ]; then c_title='1;36' c_header='1' c_select='30;46' c_footer='36'; fi
    local width=$((_COLS - 5)) count=$#
    local -a items=("$@")
    [ "$width" -ge 1 ] || width=1
    _FRAME=$'\033[H\033['"${c_title}m ${title:0:width}$c_off$eol$eol"
    [ -z "$header" ] || _FRAME+=$'\033['"${c_header}m   ${header:0:width}$c_off$eol"
    for ((i = top; i < top + page && i < count; i++)); do
        line=${items[i]:0:width}
        if [ "$i" -ne "$current" ]; then
            color=""
            # The symbol in the text carries the meaning, colour only repeats it.
            if [ "$_TUI_COLOR" = 1 ]; then
                case $line in '✓ '*) color=32 ;; '! '*) color=33 ;; '✗ '*) color='1;31' ;; '── '*) color='1;36' ;; esac
            fi
            if [ -n "$color" ]; then _FRAME+=$'\033['"${color}m   $line$c_off$eol"; else _FRAME+="   $line$eol"; fi
            continue
        fi
        printf -v pad '%*s' $((width - ${#line})) ''
        _FRAME+=$'\033['"${c_select}m > $line$pad$c_off$eol"
    done
    line="$((current + 1)) von $count  ↑↓ wählen  Enter öffnen  q zurück"
    [ "$count" -le "$page" ] || line+="  Bild↑↓ blättern"
    _FRAME+="$eol"$'\033['"${c_footer}m ${line:0:width}$c_off"$'\033[K\033[J'
}

_tui_choose() {
    local title=$1 header=$2 current=$3 top=0 page last rc=1 shown=""; shift 3
    last=$(($# - 1))
    [ "$current" -le "$last" ] || current=$last
    _TUI_COLOR=0
    if use_color 2; then _TUI_COLOR=1; fi
    _tui_open
    while true; do
        _tui_size
        page=$((_ROWS - 5)); [ -z "$header" ] || page=$((page - 1))
        [ "$page" -ge 1 ] || page=1
        # Keep the selection visible and the page filled, also after a resize.
        if [ "$top" -gt $((last + 1 - page)) ]; then top=$((last + 1 - page)); fi
        if [ "$top" -lt 0 ]; then top=0; fi
        if [ "$current" -lt "$top" ]; then top=$current; fi
        if [ "$current" -ge $((top + page)) ]; then top=$((current - page + 1)); fi
        _tui_frame "$title" "$header" "$current" "$top" "$page" "$@"
        if [ "$_FRAME" != "$shown" ]; then printf '%s' "$_FRAME" >&2; shown=$_FRAME; fi
        _tui_key || break
        case $_KEY in
            up) current=$((current - 1)) ;;
            down) current=$((current + 1)) ;;
            pageup) current=$((current - page)) ;;
            pagedown) current=$((current + page)) ;;
            home) current=0 ;;
            end) current=$last ;;
            enter) rc=0; break ;;
            back) break ;;
        esac
        if [ "$current" -lt 0 ]; then current=0; fi
        if [ "$current" -gt "$last" ]; then current=$last; fi
    done
    _tui_close
    CHOICE=$current
    return "$rc"
}

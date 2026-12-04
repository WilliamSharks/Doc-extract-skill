#!/bin/sh
# A shell is optional. Codex can perform the fourth route from SKILL.md alone.
scripts=$(CDPATH='' cd -P "${0%/*}" && pwd -P) || exit 2
for interpreter in python3 python; do
    if command -v "$interpreter" >/dev/null 2>&1 &&
       "$interpreter" -I -B -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; then
        exec "$interpreter" -B "$scripts/doc_extract.py" "$@"
    fi
done

demo=${DOC_EXTRACT_DEMO-}
previous=''
for arg in "$@"; do
    case $previous in --demo) demo=$arg ;; esac
    case $arg in --demo=*) demo=${arg#--demo=} ;; esac
    previous=$arg
done
cache=${XDG_CACHE_HOME:-${HOME}/.cache}/doc-extract/v1.0.0
for candidate in "$demo" "$PWD" "$PWD/Doc_extract" "$PWD/../Doc_extract" "$cache"; do
    [ -d "$candidate" ] || continue
    root=$(CDPATH='' cd -P "$candidate" && pwd -P) || continue
    case "$root/" in "${scripts%/scripts}"/*) continue ;; esac
    if [ -n "${DOC_EXTRACT_REVIEW_ROOT-}" ]; then
        review=$(CDPATH='' cd -P "$DOC_EXTRACT_REVIEW_ROOT" 2>/dev/null && pwd -P) || review=''
        case "$review" in '') ;; *)
            case "$root/" in "$review"/*) continue ;; esac
        ;; esac
    fi
    if [ -f "$root/main.py" ] && [ -d "$root/backend" ]; then
        parent=${root%/*}
    elif [ -f "$root/demo/main.py" ] && [ -d "$root/demo/backend" ]; then
        parent=$root
        root=$root/demo
    else
        continue
    fi
    for envdir in "$root/.venv" "$root/venv" "$parent/.venv" "$parent/venv"; do
        interpreter=$envdir/bin/python
        if [ -x "$interpreter" ] &&
           "$interpreter" -I -B -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; then
            exec "$interpreter" -B "$scripts/doc_extract.py" "$@"
        fi
    done
done

if command -v curl >/dev/null 2>&1; then
    health=$(curl --disable --silent --fail --noproxy '*' --max-time 2 http://127.0.0.1:8000/health) || health=''
elif command -v node >/dev/null 2>&1; then
    health=$(node -e '
        const req = require("node:http").get("http://127.0.0.1:8000/health", res => {
            let body = "";
            res.setEncoding("utf8");
            res.on("data", chunk => { body += chunk; if (body.length > 8192) req.destroy(); });
            res.on("end", () => { if (res.statusCode === 200) process.stdout.write(body); });
        });
        req.setTimeout(2000, () => req.destroy());
        req.on("error", () => process.exitCode = 1);
    ' 2>/dev/null) || health=''
else
    health=''
fi
case $health in
    *'"unified"'*) case $health in *'"healthy"'*)
        printf '%s\n' '{"mode":"native_http","next":"用本机 HTTP 客户端按 SKILL.md 第三顺位验证配置并继续"}'
        exit 0 ;;
    esac ;;
esac
printf '%s\n' '{"mode":"assistant","notice":"本次由助手使用已有模型直接处理文档，不是正在调用官方引擎。","next":"按 SKILL.md 第四顺位继续处理源文档"}'

#!/usr/bin/env bash
# Fetch what the tools compare with into upstream/ (ignored by git), pinned and checked, and build it.
#   tools/fetch-upstream.sh             jq's source, built, and bjq's source
#   tools/fetch-upstream.sh --jq-only   just jq and its tests, for conformance
#   tools/fetch-upstream.sh --measure   also what tools/measure needs: the inputs of its filters, and bjq built, which
#                                       takes Blood's compiler and so x86-64 Linux
# Needs curl, tar, gzip, make and a C compiler. Running it again only does what is missing.
#   upstream/jq/jq     the program every tool compares with; upstream/jq/tests/ has the tests
#   upstream/bjq/      bjq's source in apps/bjq, the regex package it uses in pkg/regex; built, upstream/bjq/bjq
#   upstream/inputs/   one file for each INPUT line below
set -euo pipefail
cd "$(dirname "$0")/.."
jobs=${JOBS:-4}
measure=false
case "${1:-}" in
  ''|--jq-only) ;;
  --measure) measure=true ;;
  *) sed -n '2,/^set/s/^# \{0,1\}//p' "$0" >&2; exit 2 ;;
esac

sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

# check FILE SHA256
check() {
  local found
  found=$(sha256 "$1")
  [ "$found" = "$2" ] || { echo "fetch-upstream: $1 has SHA-256 $found, not $2" >&2; exit 1; }
}

# download URL SHA256 FILE
download() {
  [ ! -f "$3" ] || return 0
  curl -fsSL --retry 3 -o "$3.part" "$1"
  check "$3.part" "$2"
  mv "$3.part" "$3"
}

work=upstream/downloads
mkdir -p "$work" upstream/inputs

# jq 1.8.2: the release tarball, which builds without autotools and brings its regex and decimal libraries.
if [ ! -x upstream/jq/jq ]; then
  download https://github.com/jqlang/jq/releases/download/jq-1.8.2/jq-1.8.2.tar.gz \
    71b8d6e8f5fe81f6c6d0d110e3892251f6ce76ed095abd315e26e6e1193af3af "$work/jq-1.8.2.tar.gz"
  rm -rf upstream/jq
  mkdir upstream/jq
  tar -xzf "$work/jq-1.8.2.tar.gz" -C upstream/jq --strip-components=1
  (cd upstream/jq && ./configure --quiet --disable-docs --disable-shared --with-oniguruma=builtin && make -s -j"$jobs") \
    >"$work/jq-build.log" 2>&1 || { tail -n 20 "$work/jq-build.log" >&2; exit 1; }
fi
echo "upstream/jq/jq: $(upstream/jq/jq --version)"

if [[ ${1:-} == --jq-only ]]; then exit 0; fi

# bjq v0.0.19, in the repository of the Blood language.
if [ ! -d upstream/bjq/apps/bjq ]; then
  download https://github.com/anomalyco/blood/archive/refs/tags/v0.0.19.tar.gz \
    3e63ea13f5e72df13263e733975a7276aa9685b774a0806da41d4df758cc7859 "$work/blood-0.0.19.tar.gz"
  rm -rf upstream/bjq
  mkdir upstream/bjq
  tar -xzf "$work/blood-0.0.19.tar.gz" -C upstream/bjq --strip-components=1 \
    blood-0.0.19/LICENSE blood-0.0.19/apps/bjq blood-0.0.19/pkg/regex
  echo 'Workspace { members: ["apps/bjq", "pkg/regex"] }' >upstream/bjq/workspace.blood
fi
echo "upstream/bjq/apps/bjq: v0.0.19"

$measure || exit 0

# input NAME SHA256 URL...: the files at the URLs, one after the other, each ending in one newline.
input() {
  local file=upstream/inputs/$1 want=$2 url
  shift 2
  if [ ! -f "$file" ]; then
    for url in "$@"; do
      case "$url" in
        *.gz) curl -fsSL --retry 3 "$url" | gzip -dc ;;
        *) curl -fsSL --retry 3 "$url" >"$work/part"; printf '%s\n' "$(cat "$work/part")" ;;
      esac
    done >"$file.part"
    check "$file.part" "$want"
    mv "$file.part" "$file"
  fi
  echo "$file"
}
github=https://raw.githubusercontent.com
loc=$github/microsoft/vscode-loc/08d3d9bcc308ad3acbc578ddbf13a5e0e25567ce/i18n/vscode-language-pack
main=translations/main.i18n.json
input events.ndjson 472b030e957bccc9f322e1191f0e877636fb2cf22decce39bfd9ee30b89e080f \
  https://data.gharchive.org/2015-01-01-15.json.gz
input openapi.json 1114dd55015af36db136e57fccb0fdf57d1969872ed419fd37200a7a0b3d3cb0 \
  $github/github/rest-api-description/969698b2f8d0d511d3ed208a3868d0772d4f5df6/descriptions/api.github.com/api.github.com.json
input glaciers.geojson 04fd2303d5f0ece2cf482af19d06731d745db9690501d7b0a2a4b7fe23a7726f \
  $github/nvkelso/natural-earth-vector/f1890d9f152c896d250a77557a5751a93d494776/geojson/ne_10m_glaciated_areas.geojson
input strings.json 6f5c466f3d49bb2d3c5708250503641c7d6178e76e5c0feca7969779050d7696 \
  $loc-de/$main $loc-ja/$main $loc-ko/$main $loc-ru/$main $loc-zh-hans/$main

if [ ! -x upstream/bjq/bjq ]; then
  if [ "$(uname -sm)" != "Linux x86_64" ]; then
    echo "bjq not built: Blood's compiler is fetched for x86-64 Linux only; give tools/measure a bjq of your own" >&2
    exit 0
  fi
  download https://github.com/anomalyco/blood/releases/download/v0.0.19/blood-0.0.19-linux-x86_64.tar.gz \
    1ed9c1a22f26a5de04901a0cd2ac4e5dc86fc74dc1151231d30cc01f88a1b9c8 "$work/blood-0.0.19-linux-x86_64.tar.gz"
  mkdir -p upstream/blood
  tar -xzf "$work/blood-0.0.19-linux-x86_64.tar.gz" -C upstream/blood
  blood=$(pwd -P)/upstream/blood
  (cd upstream/bjq && HOME=$blood BLOOD_BUILD_JOBS=$jobs "$blood/blood" build --release bjq.main -o bjq) \
    >"$work/bjq-build.log" 2>&1 || { tail -n 20 "$work/bjq-build.log" >&2; exit 1; }
fi
echo "upstream/bjq/bjq: $(upstream/bjq/bjq --version)"

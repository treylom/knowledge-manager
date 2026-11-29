# 로컬 본문 색인 검색 (SQLite FTS5 · 노트 전체 + 소제목 절)

`/km:search` 에 선택적으로 붙일 수 있는 **로컬 본문 전문 색인(SQLite FTS5 `unicode61`)** 안내입니다.

- **추가 설치 없음**: Python 기본 `sqlite3` 가 FTS5 를 지원하면 바로 동작합니다(임베딩 모델·외부 패키지·별도 서버가 필요 없습니다. 지원 여부는 `status` 출력의 `fts5_available` 로 확인합니다).
- **개인 정보 및 데이터 보호**:
  - DB 파일에는 노트 본문이 들어 있어서 이 저장소에 넣지 않습니다. DB 는 사용자가 자기 볼트로 직접 만듭니다. 기본 위치가 볼트 바깥 로컬 캐시 폴더라서 git 에 올라가지 않습니다(`--db` 로 바꿀 때는 볼트·저장소 바깥 경로를 고르세요).
  - 빌드 시 심볼릭 링크는 가리키는 곳과 상관없이 읽지 않고 건너뜁니다(`skipped_symlinks` 에 집계).
  - `--db` 대상 경로에 이미 일반 파일·심볼릭 링크·다른 SQLite DB가 있으면 덮어쓰지 않고 오류로 중단합니다(기존 KM FTS5 색인 파일만 교체 허용).
- **안전 폴백**: DB를 아직 만들지 않았거나 `KM_BODY_FTS=off` 로 끄거나 DB가 손상된 경우에도 `/km:search` 는 오류 없이 기존 경로(GraphRAG → Obsidian CLI → MCP → 텍스트 검색)로 그대로 동작합니다.

---

## 1. 내 볼트에서 로컬 본문 DB 만들기

플러그인으로 설치했다면 터미널에서 아래 세 줄을 칩니다(설치된 플러그인 폴더에서 대본을 찾아 실행합니다). 아래 명령은 Bash용입니다. Windows 네이티브 PowerShell에서는 아직 검증하지 않았습니다.

```bash
KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*knowledge-manager/km/*' 2>/dev/null | sort -V | tail -1)"
[ -f "$KM_FTS" ] || KM_FTS="$(find "$HOME/.claude/plugins/cache" -name km_fts5_ws.py -path '*km*' 2>/dev/null | sort -V | tail -1)"
if [ -f "$KM_FTS" ]; then python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault"; else echo "km_fts5_ws.py 를 찾지 못했습니다 — /km:km-update 로 1.8.18 이상을 받은 뒤 다시 치세요"; fi
```

저장소를 직접 클론했거나 `install-to-project.sh` 로 프로젝트에 설치했다면 아래 줄을 칩니다.

```bash
# 저장소 루트에서 실행할 때
python3 -I -B scripts/km_fts5_ws.py build --vault "/path/to/your/vault"

# install-to-project.sh 로 설치한 프로젝트 안에서 실행할 때
python3 -I -B .claude/scripts/km_fts5_ws.py build --vault "/path/to/your/vault"
```

- `--db` 를 생략하면 볼트 바깥의 로컬 캐시 폴더에 자동 저장됩니다:
  - macOS / Linux: `~/.cache/km-body-fts/<볼트이름>-<해시>.db` (`XDG_CACHE_HOME` 이 있으면 그 아래)
  - Windows: `%LOCALAPPDATA%\km-body-fts\<볼트이름>-<해시>.db` (Windows 는 아직 실제 기기 시험 전)
  - `KM_BODY_FTS_CACHE_DIR` 를 주면 OS 와 상관없이 그 폴더에 바로 저장합니다.
- 원하는 위치를 직접 지정하려면 `--db "/path/to/local/km-body.db"` 를 덧붙입니다(볼트·git 저장소 바깥 경로 권장). 이렇게 만든 DB 를 `/km:search` 가 쓰게 하려면 `KM_BODY_FTS_DB` 에 같은 경로를 넣고 `query`·`status` 에도 `--db` 를 붙입니다.
- 빌드는 임시 파일에 다 만든 뒤 한 번에 바꿔 끼우므로 도중에 오류가 나도 기존 DB가 깨지지 않습니다.
- **노트를 더하거나 고친 뒤에는 같은 `build` 명령을 다시 쳐야 새 내용이 검색됩니다**(저절로 따라가지 않습니다). 다시 만들면 기존 DB를 통째로 바꿉니다.

상태 확인(위 찾기 줄을 친 같은 터미널에서 · 새 터미널이면 찾기 두 줄부터 다시):

```bash
python3 -I -B "$KM_FTS" status --vault "/path/to/your/vault"
# 또는 저장소 루트: python3 -I -B scripts/km_fts5_ws.py status --vault "/path/to/your/vault"
```

---

## 2. 질의 예시 (직접 조회 및 `/km:search` 연동)

```bash
python3 -I -B "$KM_FTS" query \
  --vault "/path/to/your/vault" \
  --q "프롬프트 엔지니어링 기법 비교" \
  --top-k 10 \
  --format lines
# 또는 저장소 루트: python3 -I -B scripts/km_fts5_ws.py query --vault "/path/to/your/vault" --q "프롬프트 엔지니어링 기법 비교" --top-k 10 --format lines
```

- 노트 전체(`notes_fts_uni`)와 H2/H3 절 단위(`sections_fts_uni`)를 각각 BM25(낱말 일치 점수)로 검색한 뒤 1:1 RRF(`k=60`, 두 순위를 합치는 방식)로 합쳐 상위 노트를 돌려줍니다.
- `query` 명령을 직접 칠 때는 각 결과에 노트 경로, 일치한 소제목(`§ ...`), 발췌 본문이 UTF-8 160바이트 이하인 한 줄 근거 조각(`[fts-snip]`)이 함께 나옵니다. 발췌에서 일치한 낱말은 `[[ ]]` 로 감싸 보여 줍니다(위키링크가 아닙니다). 괄호 안 숫자는 순위 점수입니다.
- `/km:search` 를 실행하면 `km_cli_stage.py` 가 해당 볼트의 로컬 DB를 자동으로 감지해 상위 10건을 조회하고 최대 8건의 `[fts]` 경로·소제목 후보를 출력합니다(9건 이상이면 넘친 수는 `[fts] … 외 N건` 한 줄로 표시). GraphRAG 서버가 다른 볼트를 색인하고 있을 때(`VAULT_MODE=other`)는 로컬 DB를 열지 않습니다.
- GraphRAG 서버 결과가 없고 로컬 본문 색인에서 후보가 잡히면 답변 끝 줄이 `검색: 로컬 본문 색인(FTS5) …` 로 나옵니다.
- `/km:search` 단계의 `[fts-snip]` 한 줄 발췌는 기본값이 꺼짐(`KM_BODY_FTS_SNIPPET=off`)입니다. 발췌 줄을 함께 보려면 `KM_BODY_FTS_SNIPPET=on` 으로 켭니다.

---

## 3. 끄기 및 폴백 동작

아래 환경변수는 **Claude Code 를 켜기 전에 셸에 넣어 두어야** `/km:search` 가 봅니다. 예: 셸 설정 파일(`~/.zshrc`·`~/.bashrc`)에 `export KM_BODY_FTS=off` 를 넣은 뒤 Claude Code 를 다시 켭니다. 끄는 가장 쉬운 방법은 로컬 캐시의 DB 파일을 지우거나 다른 곳으로 옮기는 것입니다(그러면 `FTS_STATE=absent` 로 건너뜁니다).

| 상황 | 환경변수 / 조건 / 상태 표시 | 동작 |
|---|---|---|
| 기본 자동 감지 | `KM_BODY_FTS=auto` (기본값) | 볼트용 로컬 DB가 있으면 실행, 없으면 `FTS_STATE=absent` 로 조용히 건너뜀 |
| 명시적 끄기 | `KM_BODY_FTS=off` | DB를 열지 않고 `FTS_STATE=off` 로 기존 검색 경로만 실행 |
| 다른 위치 DB 지정 | `KM_BODY_FTS_DB=/path/to/db` | 지정 경로의 DB를 읽기 전용(`mode=ro`)으로 조회 |
| 근거 조각 켜기/끄기 | `KM_BODY_FTS_SNIPPET=off` (기본값) / `on` | 기본은 `[fts]` 줄(경로·소제목)만 출력, `on` 일 때 발췌가 160바이트 이하인 `[fts-snip]` 줄 추가 |
| 일치 0건 | `FTS_STATE=empty` | 질문에 맞는 노트가 없음 — DB를 만든 뒤 더한 노트라면 `build` 를 다시 실행 |
| DB 없음·손상·모듈/FTS5 미지원 | `absent` · `error(...)` · `unavailable(...)` | 상태 줄만 표시하고 exit 0 으로 기존 단계 계속 진행 |

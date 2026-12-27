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

플러그인으로 설치했다면 터미널에서 아래 두 줄을 칩니다(설치된 플러그인 폴더에서 대본을 찾아 실행합니다). 아래 명령은 Bash용입니다. Windows 네이티브 PowerShell에서는 아직 검증하지 않았습니다.

```bash
KM_FTS="$(find "$HOME/.claude/plugins/cache" -path '*/km/*/scripts/km_fts5_ws.py' 2>/dev/null | sed -E 's#^.*/km/([^/]+)/scripts/#\1 &#' | sort -V | tail -1 | sed 's/^[^ ]* //')"
if [ -f "$KM_FTS" ]; then python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault"; else echo "km_fts5_ws.py 를 찾지 못했습니다 — 터미널에서 claude plugin marketplace update tofukyung-plugins 와 claude plugin update km@tofukyung-plugins 를 차례로 실행해(전에 km@knowledge-manager 로 설치했으면 tofukyung-plugins 자리에 knowledge-manager) 1.8.18 이상을 받은 뒤 다시 치세요"; fi
```

저장소를 직접 클론했거나 `install-to-project.sh` 로 프로젝트에 설치했다면 환경에 맞는 한 줄을 칩니다.

저장소 루트에서:

```bash
python3 -I -B scripts/km_fts5_ws.py build --vault "/path/to/your/vault"
```

`install-to-project.sh` 로 설치한 프로젝트 안에서:

```bash
python3 -I -B .claude/scripts/km_fts5_ws.py build --vault "/path/to/your/vault"
```

- `--db` 를 생략하면 볼트 바깥의 로컬 캐시 폴더에 자동 저장됩니다:
  - macOS / Linux: `~/.cache/km-body-fts/<볼트이름>-<해시>.db` (`XDG_CACHE_HOME` 이 있으면 그 아래)
  - Windows: `%LOCALAPPDATA%\km-body-fts\<볼트이름>-<해시>.db` (Windows 는 아직 실제 기기 시험 전)
  - `KM_BODY_FTS_CACHE_DIR` 를 주면 OS 와 상관없이 그 폴더에 바로 저장합니다. 이때 `/km:search` 가 그 DB 를 찾게 하려면 Claude Code 를 켜기 전 셸에도 같은 값을 넣어 둡니다(3절 첫 문단).
- 원하는 위치를 직접 지정하려면 `--db "/path/to/local/km-body.db"` 를 덧붙입니다(볼트·git 저장소 바깥 경로 권장). 이렇게 만든 DB 를 `/km:search` 가 쓰게 하려면 `KM_BODY_FTS_DB` 에 같은 경로를 넣고 `query`·`status` 에도 `--db` 를 붙입니다.
- 빌드는 임시 파일에 다 만든 뒤 한 번에 바꿔 끼우므로 도중에 오류가 나도 기존 DB가 깨지지 않습니다.
- **한 번 만들어 두면 KM 으로 저장할 때마다(`/km:knowledge-manager` · `/km:bulk` · `/km:reform apply`) 뒤에서 저절로 다시 만듭니다.** Obsidian 이나 다른 편집기로 직접 고친 노트는 `/km:index rebuild` 나 같은 `build` 명령을 칠 때 들어갑니다. 그 전에도 `/km:search` 는 색인을 만든 뒤에 고친 노트를 따로 살펴, 질문의 낱말이 든 것을 5개까지 함께 보여 줍니다. 다시 만들면 기존 DB를 통째로 바꿉니다.

상태 확인(위 찾기 줄을 친 같은 터미널에서 · 새 터미널이면 찾기 두 줄부터 다시):

```bash
python3 -I -B "$KM_FTS" status --vault "/path/to/your/vault"
```

저장소 클론이나 프로젝트 설치본에서는 이 문서의 `"$KM_FTS"` 를 `scripts/km_fts5_ws.py` 나 `.claude/scripts/km_fts5_ws.py` 로 바꿔 칩니다.

### 화면에 보여 줄 때: 줄 글 출력과 색인에서 뺄 폴더

`build` 와 `status` 는 기본으로 JSON 을 냅니다(다른 도구가 읽기 쉬운 형태). 사람이 화면으로 읽을 때는 `--format lines` 를 붙이면 한국어 몇 줄로 나옵니다 — `query --format lines` 와 같은 이름입니다. 기본값은 JSON 그대로입니다.

```bash
python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault" --format lines
python3 -I -B "$KM_FTS" status --vault "/path/to/your/vault" --format lines
```

`build` 줄 글에는 노트 수 · 절 수 · 색인 파일 위치와 크기 · 걸린 시간이, `status` 줄 글에는 상태(정상·없음·손상) · FTS5 지원 여부 · 노트 수 · 절 수 · 마지막으로 만든 시각이 나옵니다.

검색 결과에 섞이면 안 되는 폴더(예: 연습 볼트의 정답 폴더·원본 폴더)는 `build` 에서 `--exclude <볼트 기준 폴더>` 로 뺍니다. 여러 번 줄 수 있고, 기본은 아무것도 빼지 않고 전부 넣습니다.

```bash
python3 -I -B "$KM_FTS" build --vault "/path/to/your/vault" --exclude 90-정답 --exclude 00-원본 --format lines
```

- 폴더는 볼트 맨 위에서부터 적은 상대 경로입니다(`90-정답`, `00-원본/하위`). 그 폴더 아래 노트는 모두 색인에서 빠집니다. 절대 경로와 `..` 는 거절합니다(종료 코드 2).
- 이름이 맞는 폴더가 볼트에 없으면 색인은 만들어지고, 줄 글에 «(그런 폴더 없음)» 이 붙습니다 — 오타를 알아채기 위해서입니다.
- 뺀 폴더는 색인 파일 안에도 적혀서 `status` 가 보여 줍니다. `build` 를 직접 다시 칠 때는 `--exclude` 를 또 줘야 같은 폴더가 빠집니다(안 주면 전부 들어갑니다). 늘 뺄 폴더는 `/km:index exclude add <폴더>` 로 정하세요. 볼트의 `km-config.json` 에 적혀, 저절로 다시 만들 때도 빠지고 검색 결과에도 나오지 않습니다.

---

## 2. 질의 예시 (직접 조회 및 `/km:search` 연동)

```bash
python3 -I -B "$KM_FTS" query \
  --vault "/path/to/your/vault" \
  --q "프롬프트 엔지니어링 기법 비교" \
  --top-k 10 \
  --format lines
```

- 노트 전체(`notes_fts_uni`)와 H2/H3 절 단위(`sections_fts_uni`)를 각각 BM25(낱말 일치 점수)로 검색한 뒤 1:1 RRF(`k=60`, 두 순위를 합치는 방식)로 합쳐 상위 노트를 돌려줍니다.
- «환불이 안 되는 경우» · «예약을 받지 않는 날» · «반품 불가»처럼 부정이 든 질문이면, 그 낱말(환불 · 예약 · 반품) 바로 곁에 부정이 적힌 노트를 순위에 조금 더 올립니다. 질문이 길수록 덜 올립니다. 색인을 다시 지을 필요는 없습니다. 부정이 없는 질문의 결과는 그대로입니다. «말고 · 빼고»는 그 낱말이 든 노트를 빼 주지 않습니다.
- `query` 명령을 직접 칠 때는 각 결과에 노트 경로, 일치한 소제목(`§ ...`), 발췌 본문이 UTF-8 160바이트 이하인 한 줄 근거 조각(`[fts-snip]`)이 함께 나옵니다. 발췌에서 일치한 낱말은 `**낱말**` 처럼 별표 두 개로 감싸 보여 줍니다. `[[ ]]` 는 노트에 있던 위키링크 그대로입니다. 괄호 안 숫자는 순위 점수입니다.
- `/km:search` 를 실행하면 `km_cli_stage.py` 가 해당 볼트의 로컬 DB를 자동으로 감지해 상위 10건을 조회하고 최대 8건의 `[fts]` 경로·소제목 후보를 출력합니다(9건 이상이면 넘친 수는 `[fts] … 외 N건` 한 줄로 표시). GraphRAG 서버의 색인이 이 볼트의 것으로 확인되지 않을 때(`VAULT_MODE=other`)도 볼트 경로가 있으면 이 볼트의 로컬 DB를 조회합니다(볼트 경로가 없을 때만 열지 않습니다).
- GraphRAG 서버 결과가 없고 로컬 본문 색인에서 후보가 잡히면 답변 끝 줄이 `검색: 로컬 본문 색인(FTS5) …` 로 나옵니다.
- `/km:search` 단계의 `[fts-snip]` 한 줄 발췌는 기본값이 꺼짐(`KM_BODY_FTS_SNIPPET=off`)입니다. 발췌 줄을 함께 보려면 `KM_BODY_FTS_SNIPPET=on` 으로 켭니다.

---

## 3. 끄기 및 폴백 동작

아래 환경변수는 **Claude Code 를 켜기 전에 셸에 넣어 두어야** `/km:search` 가 봅니다. 예: 셸 설정 파일(`~/.zshrc`·`~/.bashrc`)에 `export KM_BODY_FTS=off` 를 넣은 뒤 Claude Code 를 다시 켭니다. 끄는 가장 쉬운 방법은 로컬 캐시의 DB 파일을 지우거나 다른 곳으로 옮기는 것입니다(그러면 `FTS_STATE=absent` 로 건너뜁니다).

| 상황 | 환경변수 / 조건 / 상태 표시 | 동작 |
|---|---|---|
| 기본 자동 감지 | `KM_BODY_FTS=auto` (기본값) | 볼트용 로컬 DB가 있으면 실행, 없으면 `FTS_STATE=absent` 로 조용히 건너뜀 |
| 명시적 끄기 | `KM_BODY_FTS=off` | DB를 열지 않고 `FTS_STATE=off` 로 기존 검색 경로만 실행 |
| 다른 위치 DB 지정 | `KM_BODY_FTS_DB=/path/to/db` | 지정 경로의 DB를 읽기 전용(`mode=ro`)으로 조회. 볼트 하나에 하나씩 쓰세요. 이 볼트의 것이라고 적힌 색인만 쓰고, 아니면 할 일을 한 줄로 알립니다. 2.0.5까지 지은 색인은 `/km:index rebuild`를 한 번 하면 됩니다(앞 색인은 옆에 남습니다). 네트워크 디스크에 두고 여러 기기가 함께 쓰는 색인은 한 기기에서만 지으세요. 잠금을 지원하지 않는 디스크에서는 두 기기가 동시에 짓는 것을 막지 못합니다 |
| 근거 조각 켜기/끄기 | `KM_BODY_FTS_SNIPPET=off` (기본값) / `on` | 기본은 `[fts]` 줄(경로·소제목)만 출력, `on` 일 때 발췌가 160바이트 이하인 `[fts-snip]` 줄 추가 |
| 일치 0건 | `FTS_STATE=empty` | 질문에 맞는 노트가 없음 — DB를 만든 뒤 직접 더한 노트라면 `/km:index rebuild` 나 `build` 를 다시 실행 |
| DB 없음·손상·모듈/FTS5 미지원 | `absent` · `error(...)` · `unavailable(...)` | 상태 줄만 표시하고 exit 0 으로 기존 단계 계속 진행 |

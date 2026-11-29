# 로컬 본문 색인 검색 (Whole+Section SQLite FTS5)

`/km:search` 에 선택적으로 붙일 수 있는 **로컬 본문 전문 색인(SQLite FTS5 `unicode61`)** 안내입니다.

- **추가 설치 없음**: Python 표준 라이브러리(`sqlite3`, `zlib`)만 사용합니다. PyTorch·외부 패키지·별도 서버가 필요 없습니다.
- **개인 정보 보호**: DB 파일은 사용자의 노트 본문을 담으므로 저장소(git)에 절대 포함되지 않으며, 사용자가 자기 볼트에서 직접 만들고 로컬 캐시 폴더에만 보관합니다.
- **안전 폴백**: DB를 아직 만들지 않았거나 `KM_BODY_FTS=off` 로 끄거나 DB가 손상된 경우에도 `/km:search` 는 오류 없이 기존 경로(GraphRAG → Obsidian CLI → MCP → 텍스트 검색)로 그대로 동작합니다.

---

## 1. 내 볼트에서 로컬 본문 DB 만들기

```bash
python3 -I -B scripts/km_fts5_ws.py build --vault "/path/to/your/vault"
```

- `--db` 를 생략하면 볼트 바깥의 로컬 캐시 폴더에 자동 저장됩니다:
  - macOS / Linux: `~/.cache/km-body-fts/<볼트이름>-<해시>.db` (`XDG_CACHE_HOME` 우선)
  - Windows: `%LOCALAPPDATA%\km-body-fts\<볼트이름>-<해시>.db`
- 원하는 위치를 직접 지정하려면 `--db "/path/to/local/km-body.db"` 를 덧붙입니다(볼트·git 저장소 바깥 경로 권장).
- 빌드는 임시 파일에 먼저 쓴 뒤 원자적으로 교체하므로, 도중에 끊겨도 기존 DB가 깨지지 않습니다.

상태 확인:

```bash
python3 -I -B scripts/km_fts5_ws.py status --vault "/path/to/your/vault"
```

---

## 2. 질의 예시 (본문 근거 조각 포함)

```bash
python3 -I -B scripts/km_fts5_ws.py query \
  --vault "/path/to/your/vault" \
  --q "프롬프트 엔지니어링 기법 비교" \
  --top-k 10 \
  --format lines
```

- 노트 전체(`notes_fts_uni`)와 H2/H3 절 단위(`sections_fts_uni`)를 각각 BM25로 검색한 뒤 1:1 RRF(`k=60`)로 합쳐 상위 노트를 돌려줍니다.
- 각 결과는 노트 경로, 일치한 소제목(`§ ...`), UTF-8 160바이트 이하 한 줄 근거 조각(`[fts-snip]`)을 함께 제공합니다.
- `/km:search` 를 실행하면 `scripts/km_cli_stage.py` 가 해당 볼트의 로컬 DB를 자동으로 감지해 `[fts]`·`[fts-snip]` 후보를 함께 출력합니다(`VAULT_MODE=other` 일 때는 로컬 접근 0회 규칙을 지킵니다).

---

## 3. 끄기 및 폴백 동작

| 상황 | 환경변수 / 조건 | 동작 |
|---|---|---|
| 기본 자동 감지 | `KM_BODY_FTS=auto` (기본값) | 볼트용 로컬 DB가 있으면 실행, 없으면 `FTS_STATE=absent` 로 조용히 건너뜀 |
| 명시적 끄기 | `KM_BODY_FTS=off` | DB를 열지 않고 `FTS_STATE=off` 로 기존 검색 경로만 실행 |
| 다른 위치 DB 지정 | `KM_BODY_FTS_DB=/path/to/db` | 지정 경로의 DB를 읽기 전용(`mode=ro`)으로 조회 |
| 근거 조각 끄기 | `KM_BODY_FTS_SNIPPET=off` | `[fts]` 경로만 출력하고 `[fts-snip]` 줄 생략 |
| DB 없음·손상·FTS5 미지원 | 자동 감지 | `FTS_STATE=absent` 또는 `error(...)` 만 표시하고 exit 0 으로 기존 단계 계속 진행 |

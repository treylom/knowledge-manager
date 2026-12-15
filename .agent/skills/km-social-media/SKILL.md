---
name: km-social-media
description: Extract content from Threads, Instagram with reply collection and depth control
---

# Social Media Content Extraction

> Threads, Instagram 등 소셜 미디어 콘텐츠 추출 가이드

---

## 🛑 MANDATORY - Depth 선택 질문 필수!

```
┌─────────────────────────────────────────────────────┐
│ ⚠️ MANDATORY CHECKPOINT                              │
│                                                      │
│ 소셜 미디어 URL 처리 시 반드시 depth를 물어야 합니다! │
│                                                      │
│ ⚠️ 이 질문 없이 스크래핑 시작 = 잘못된 동작!          │
│                                                      │
│ 자동 스킵 허용 조건:                                  │
│ - "빠르게" 키워드 → depth=1 자동 적용                 │
│ - "전체", "다" 키워드 → depth=2 자동 적용             │
│ - 키워드 없음 → 반드시 질문!                          │
└─────────────────────────────────────────────────────┘
```

---

## 🔄 URL 정규화 (MANDATORY)

소셜 미디어 URL 처리 전 **반드시** 정규화 수행:

| 입력 URL | 정규화 결과 |
|----------|-------------|
| `threads.net/@user/post/...` | `threads.com/@user/post/...` |
| `www.threads.com/@user/post/...` | `threads.com/@user/post/...` |
| `m.threads.com/@user/post/...` | `threads.com/@user/post/...` |
| `instagram.com/p/...` | `instagram.com/p/...` (변경 없음) |
| `www.instagram.com/p/...` | `instagram.com/p/...` |
| `m.instagram.com/p/...` | `instagram.com/p/...` |

```javascript
function normalize_social_url(url) {
  // Threads 정규화 (threads.net → threads.com)
  url = url.replace(/threads\.net/g, 'threads.com')
  url = url.replace(/www\.threads\.com/g, 'threads.com')
  url = url.replace(/m\.threads\.com/g, 'threads.com')

  // Instagram 정규화
  url = url.replace(/www\.instagram\.com/g, 'instagram.com')
  url = url.replace(/m\.instagram\.com/g, 'instagram.com')

  return url
}
```

**⚠️ 정규화 없이 크롤링 시작 = 잘못된 동작!**

---

## Depth 선택 질문 (필수!)

소셜 미디어 URL 감지 시 **반드시** 물어야 합니다:

```
🔄 답글 수집 범위를 선택해주세요:

1) depth=1: 직접 답글만 (빠름)
   - 본문 + 직접 달린 답글만 수집

2) depth=2: 답글의 답글까지 (더 완전한 맥락)
   - 본문 + 모든 답글 + 중첩 답글까지 수집

기본값(depth=2)을 사용하시겠습니까?
```

---

## 지원 플랫폼

| Platform | URL Pattern | 여는 길 |
|----------|-------------|---------|
| Threads | `threads.net/@*/post/*` | 브라우저 자동 탐색(Aside → ego lite) |
| Instagram | `instagram.com/p/*` | 브라우저 자동 탐색(Aside → ego lite) |

---

## 크롤링 워크플로우

### Step 1: 메인 포스트 접근

`$km:km-browser-abstraction` 의 «Browser auto-detect» 블록을 한 번 돌려 `provider`·`bin` 을 얻는다.

```bash
# provider=aside
"<bin>" exec "Open [URL], scroll until no more replies load, and return the post and every reply verbatim, without summarizing. Include author, date, and image descriptions."
# provider=ego → the taskSpace("km read") block; for scrolling read `"<bin>" skill` first and use only the APIs it lists
# provider=fallback → do not invent the post: tell the user a real browser is needed (Aside or ego lite) and offer to work from pasted text
```

### Step 2: Depth에 따른 답글 수집

- **depth=1 (직접 답글만)**: 메인 포스트 페이지의 답글만 파싱 — 추가 열기 없음.
- **depth=2 (답글의 답글까지)**: 답글 URL 을 모아 같은 브라우저로 하나씩 차례로 연다(Aside·ego lite 는 동시에 여러 개를 돌리지 않는다).

---

## 저장·전달 전 완결성 확인

[수집 결과 완결성 확인](../../../skills/km-social-media.md#수집-결과-완결성-확인)을 적용한 뒤 아래 형식으로 결과를 저장·전달한다. `🧵`로 표시된 저자 스레드의 답글을 확인하지 못했다면 본문만 확보한 것으로 명시한다.

## 출력 형식

```markdown
---
tags: [threads, 소셜미디어, {주제태그}]
source: {original_url}
author: {작성자}
aliases: [{영문 또는 다른 표기}]
created: {YYYY-MM-DD 작성일}
date: {YYYY-MM-DD 작성일}
captured: {YYYY-MM-DD 수집일}
depth: {1 or 2}
---

# {제목 또는 첫 문장}

## 본문
{메인 포스트 내용}

## 답글
### @replier1
{답글 내용}

### @replier2
{답글 내용}

---

## 관련 노트
- [[연결된 노트]]
```

---

## MCP 도구 (Antigravity/Gemini CLI)

| 작업 | 도구 |
|------|------|
| Vault 검색 | `mcp_obsidian_search_vault` |
| 노트 저장 | `mcp_obsidian_create_note` |

> **참고**: 싱글 언더스코어(`_`) 사용

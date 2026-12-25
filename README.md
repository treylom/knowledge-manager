# Knowledge Manager

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/hero-dark.webp">
    <img src="docs/assets/readme/hero-light.webp" alt="글과 영상과 문서가 문을 지나 서로 이어진 노트가 되고, 질문하면 답으로 돌아오는 그림" width="100%">
  </picture>
</p>

**링크·PDF·한글 문서를 서로 이어진 노트로 정리하고, 물어보면 출처와 함께 찾아 주는 Claude Code 플러그인이에요.**

[![Version](https://img.shields.io/github/v/release/treylom/knowledge-manager?label=version)](https://github.com/treylom/knowledge-manager/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Claude Code Plugin](https://img.shields.io/badge/Claude%20Code-Plugin-purple)](https://claude.com/blog/claude-code-plugins)
[![GitHub Stars](https://img.shields.io/github/stars/treylom/knowledge-manager?style=social)](https://github.com/treylom/knowledge-manager/stargazers)

- **서버 없이 바로 시작해요.** 내 PC 색인만으로 노트를 찾아요.
- **자료가 답이 되고, 답이 다시 자료가 돼요.** 모으기부터 찾기·프로젝트 저장·재활용까지 한 바퀴로 이어져요.
- **노트는 내 것으로 남아요.** 내 컴퓨터의 마크다운 파일이라 KM을 지워도 그대로예요.

[설치](#설치-3줄) · [한 바퀴 흐름](#자료-하나가-한-바퀴를-돌아요) · [얼마나 잘 찾나](#얼마나-잘-찾나-벤치-결과) · [English](README.en.md)

---

## 설치 (3줄)

Claude Code와 Python 3만 있으면 시작할 수 있어요. Obsidian은 없어도 돼요.

```text
/plugin marketplace add treylom/knowledge-manager
/plugin install km@knowledge-manager
/km:setup
```

**2.0.2 이하를 쓰고 있다면 먼저 업데이트하세요.** 볼트 정리 중 노트가 사라질 수 있던 문제를 2.0.3에서 고쳤어요([설치와 업데이트](docs/guide.ko.md#설치와-업데이트)).

`/km:setup`이 볼트(노트를 모아 두는 폴더) 경로, 도구 연결, 간단한 프로필 인터뷰를 차례로 안내해요. 플러그인 없이 저장소를 클론해 쓰는 방법은 [개발자용 안내](docs/guide.ko.md#저장소-클론-및-프로젝트-직접-설치)에 있어요.

### 처음 해 볼 세 가지

1. **노트 하나 저장하기**: `/km:knowledge-manager <읽고 싶은 글의 링크>`
2. **질문 하나 해 보기**: `/km:search <저장한 글의 주제>`
3. **결과 확인하기**: 답변 아래에 붙은 출처 노트 경로와 마지막 줄 `검색: <검색 방식>`을 확인해요.

---

## 자료 하나가 한 바퀴를 돌아요

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/flow-overview-phone.ko.webp">
    <img src="docs/assets/readme/flow-overview.ko.webp" alt="KM이 도는 한 바퀴. 자료를 모아 볼트에 노트로 저장하고, 찾기, 종합, 다시 찾기, 프로젝트에 저장, 색인과 정리, 찾아서 활용을 거쳐 다시 찾기로 돌아와요." width="100%">
  </picture>
</p>

KM은 자료를 저장하고 끝내지 않아요. 동호회 메모 한 장(«토요일은 체육관 공사. 모임은 일요일로 변경.»)이 **모으기 → 찾기 → 종합 → 다시 찾기 → 프로젝트에 저장 → 색인과 정리 → 찾아서 활용**까지 한 바퀴를 돌아 다음 질문의 근거가 되는 흐름을 차례로 보여 드릴게요.

---

## 모으기

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-1-collect-phone.ko.webp">
    <img src="docs/assets/readme/step-1-collect.ko.webp" alt="1단계 모으기. 링크나 파일을 넣으면 볼트에 새 노트가 생기고, 만들어 둔 내 PC 색인이 있으면 새로 고쳐요." width="100%">
  </picture>
</p>

웹 링크·YouTube·PDF·한글(HWP·HWPX)·텍스트 파일을 `/km:knowledge-manager` 한 줄로 마크다운 노트로 저장해요. 시연에서 동호회 메모를 넣자 새 노트에 날짜·태그·출처·관련 노트 칸이 정리됐고, 기존 «정기모임 안내» 노트와 위키링크로 이어졌어요.

공개된 KM 2.0.4에서는 웹 링크·문서 저장을 지원하고, 카카오톡은 내보낸 TXT 파일이 든 폴더를 `/km:bulk <폴더>`에 넣어 정리할 수 있어요. Slack·Discord에서 바로 가져오기와 지난 대화를 노트로 옮기는 전용 명령은 없어요.

<details>
<summary><b>저장 실제 화면 보기</b></summary>

<p align="center">
  <img src="docs/assets/readme/screen-save.webp" alt="PDF를 노트 한 장으로 저장한 뒤의 화면. 노트에 담은 것, 만들거나 고친 파일의 표가 나온다." width="820">
</p>

원본 파일은 옮기거나 지우지 않아요. 다만 원본 파일 자체를 볼트에 복사하지도 않으며, 노트에 정리한 내용과 머리말(프론트매터) `source` 칸에 주소나 파일 이름만 남겨요.

</details>

---

## 찾기 (대화 맥락 포함)

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-2-search-phone.ko.webp">
    <img src="docs/assets/readme/step-2-search.ko.webp" alt="2단계 찾기. 지난 대화, 그래프 색인, 내 PC 색인을 차례로 찾아요. 지난 대화는 따로 보여 주고, 답이 없는 곳은 건너뛰어요." width="100%">
  </picture>
</p>

처음 설치하면 **내 PC 색인**만으로 시작하고, **지난 대화**와 **검색 서버**는 필요할 때 더해요. 지난 대화 → 검색 서버 → 내 PC 색인 차례로 찾아요. 검색 서버는 설치하지 않아도 되지만, KM은 따로 끄지 않으면 내 컴퓨터의 기본 주소에 서버가 있는지 먼저 물어보고, 답이 없으면 넘어가요. **내 PC 색인**은 검색 서버를 켜 두었더라도 매번 함께 돌고, 지난 대화는 노트와 합치지 않고 따로 보여 줘요.

서버 없이 쓰려면 Claude Code를 켜는 폴더의 `km-config.json`에 `"search": { "graphrag": false }`를 적으세요([끄는 법과 한계](docs/guide.ko.md#kmsearch--vault-검색)).
2.0.4는 서버가 다른 볼트의 것인지 노트의 자리와 이름으로만 가려서, 이름이 같은 노트가 있으면 잘못 볼 수 있어요. 다른 볼트를 색인한 서버는 연결하지 마세요.

| 방식 | 무엇으로 찾나요 | 언제 쓰나요 | 켜는 법 | 좋은 점 |
|---|---|---|---|---|
| Tier 0 · 지난 대화 | Claude Code와 나눈 대화 | 전에 왜 그렇게 정했는지 찾을 때 | 선택 · [memory-bank](docs/guide.ko.md#지난-대화도-같이-찾기선택--다른-플러그인) 플러그인 | 노트와 섞지 않고 따로 보여 줘요 |
| Tier 1 · 검색 서버 | 뜻, 낱말, 링크와 태그로 만든 관계 | 내 PC 색인이 자주 못 찾을 때 | 선택 · `/km:tofugraph` | 시험에서 내 PC 색인이 못 찾던 질문의 답이 좋아졌어요(조건은 아래 벤치 결과) |
| **Tier 2 · 내 PC 색인** | 목차, 본문 낱말, 바로 이어진 노트, 최근에 고친 노트 | 검색할 때마다 | **기본** · `/km:setup`에서 색인 만들기 | 서버가 필요 없어요. 색인에서 낱말을 찾는 데 0.47밀리초였어요(중앙값 · 노트 23,839장 · 답이 나오는 시간은 아님) |
| Tier 3~4 · 마지막 수단 | Obsidian 연결, 글자 그대로 찾기 | 앞 단계에서 못 찾았을 때 | 자동(Obsidian 연결은 설정했을 때) | 색인을 아직 안 만들었어도 한 번 더 찾아요 |
| 덧붙임 · 읽고 다시 찾기 | 찾은 노트에서 얻은 새 검색어 | 답이 여러 노트에 나뉘어 있을 때 | 선택 · 깊은·넓은 검색 + 서버·`KURE-Reranker-nano`·동의·검색 서버에 색인된 노트 50개 초과·단서 있음 | 시험에서 여러 노트에 나뉜 근거를 더 찾았어요(조건은 아래 벤치 결과) |

같은 대화 창 안에서는 «왜 일요일로 바꿨지?»처럼 앞 답을 이어서 물을 수 있어요. 다른 대화 창으로 맥락을 자동 이어받는 기능은 2.0.4에 아직 없어요.

---

## 종합

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-3-synthesize-phone.ko.webp">
    <img src="docs/assets/readme/step-3-synthesize.ko.webp" alt="3단계 종합. 찾은 노트의 본문을 읽고 출처를 붙여 답해요. 답은 아직 파일이 아니에요." width="100%">
  </picture>
</p>

찾은 노트들의 원문을 직접 읽고 출처가 달린 답 한 장으로 정리해요. 동호회 메모와 기존 노트를 함께 찾아 «토요일에 체육관 공사가 있어서 바꾼 것으로 보입니다. 다만 노트에 "공사 때문에"라고 직접 적혀 있지는 않습니다.»처럼 원문에 직접 적혀 있지 않은 내용까지 구분해 알려 줘요.

<p align="center">
  <img src="docs/assets/readme/screen-search.webp" alt="/km:search로 팀 위키의 끊어진 링크를 언제 몇 분 동안 점검하는지 물었을 때의 화면. 매주 금요일 오후 4시에 15분 동안이라는 답 아래에 원문에 답이 없는 것, 근거 노트 경로, 연결된 노트, 어떻게 찾았는지가 차례로 나온다." width="820">
</p>

실제 화면이에요. 답과 근거 노트의 위치, 원문에 답이 없는 것까지 알려 줘요.

<sub>KM 2.0.3 · Claude Opus 5.6 · 검색 서버 없이 연습 볼트에서 2026년 12월 23일에 실행했어요. 터미널의 글과 색을 그대로 그림으로 옮겼고, 필요한 부분만 잘라 담았어요. 답의 모양은 볼트와 질문에 따라 달라져요.</sub>

---

## 다시 찾기

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-4-research-phone.ko.webp">
    <img src="docs/assets/readme/step-4-research.ko.webp" alt="4단계 다시 찾기. 결과가 모자라면 낱말을 바꿔 다시 찾아요." width="100%">
  </picture>
</p>

한 번 찾아서 근거가 모자라면 말을 바꿔 다시 찾거나, 먼저 찾은 노트에서 단서를 얻어 새 검색어로 한 번 더 찾아요. «일요일 시각과 장소»처럼 노트에 없는 내용은 지어내지 않고 없다고 답하고, 부족한 자료(예: 카카오톡 대화 파일)를 채운 뒤 다시 물으면 새 노트를 근거로 답해요.

읽고 다시 찾기를 켜면 새 검색어를 만들려고 노트 앞부분을 Claude에게 보내요.

<details>
<summary><b>읽고 다시 찾기 켜는 방법 보기</b></summary>

깊은 검색(`/km:search-d`)은 서버 없이도 노트를 8장까지 읽어요. «읽고 다시 찾기»는 깊은 검색이나 넓은 검색(`/km:search-w`)이고, 검색 서버·순위 모델(`KURE-Reranker-nano`)·새 검색어 생성 동의·검색 서버에 색인된 노트 50개 초과 조건이 **모두** 맞으며, 먼저 찾은 노트에서 쓸 단서가 있을 때만 돌아요([설정하는 법](docs/benchmarks.ko.md#시험과-같은-모델로-쓰려면)). 빠른 검색(`/km:search-q`)에서는 안 돌아요.

</details>

---

## 얼마나 잘 찾나 (벤치 결과)

좋다고 말하기 전에 직접 재 봤어요. 모두 시험용 설정의 값이고, 시험마다 볼트와 질문이 달라요.

### 우리 시험 1·2 — 어려운 질문일수록

<p align="center">
  <img src="docs/assets/readme/chart-deep-search.ko.webp" alt="한 번 검색과 읽고 다시 찾기를 비교한 막대그래프. 앞 5개 안에 근거를 모두 찾은 질문은 26.9퍼센트와 94.0퍼센트로 67.1퍼센트포인트 높고, 정답과 정확히 일치한 답은 27.2퍼센트와 71.6퍼센트로 44.4퍼센트포인트 높다. 차이에는 다시 찾기와 순위 다시 매기기가 함께 들어 있다" width="400" align="top">
  <img src="docs/assets/readme/chart-hard-questions.ko.webp" alt="내 PC 색인만 쓸 때와 검색 서버를 더할 때의 답 점수 막대그래프. 실제 볼트 시험 120문항 중 채점이 끝난 116문항이다. 어려운 질문 62문항은 4.70에서 38.31로 33.61점 높고, 보통 39문항은 35.36에서 53.85로 18.49점 높고, 쉬운 15문항은 76.67에서 73.33으로 3.34점 낮다. 어려운 질문은 내 PC 색인이 근거를 하나도 못 찾은 묶음이다" width="400" align="top">
</p>

한 번 찾을 때는 근거를 모두 찾은 질문이 26.9%였어요. 읽고 다시 찾으며 순위도 다시 매기니 94.0%였어요.

내 PC 색인이 근거를 하나도 못 찾던 질문은 서버를 더하자 4.70점에서 38.31점이 됐어요.

다시 찾기 시험은 새 검색어를 2개씩 만들었고 KM은 보통 1개라, 내 볼트에서 같은 폭으로 오른다는 뜻은 아니에요. 원래 잘 찾던 쉬운 질문은 76.67점에서 73.33점으로 조금 내려갔어요. 그래서 내 PC 색인으로 시작하고, 자주 못 찾을 때 서버를 켜는 것을 권해요.

### 우리 시험 3 — 비슷한 점수, 더 적은 호출

<p align="center">
  <img src="docs/assets/readme/chart-less-work.ko.webp" alt="Claude Code 기본 도구와 KM 시험 구성을 비교한 막대그래프. 도구 호출은 1,115회와 718회로 36퍼센트 적고, 답 점수는 88.71점과 88.26점이며, 누적 입력 토큰은 5,164만과 3,877만으로 25퍼센트 적다. 노트 23,839장 볼트에서 같은 질문 96개로 쟀다. 답 점수는 93문항의 평균이고, 88.71점과 88.26점의 차이는 통계로 가를 수 없어요." width="540">
</p>

Claude Code 기본 도구와 답 점수의 차이는 통계로 가를 수 없었고, 도구 호출은 36% 적었어요. 점수는 93문항의 평균이고(같은 질문끼리의 비교는 92문항), 도구 호출과 토큰은 96문항의 합이에요.

이 시험 구성은 지금 내려받는 KM에 들어 있지 않아요. 답에 섞인 틀린 내용은 점수에서 빼지 않았어요. 같은 시험에서 기본 도구를 막고 이전 KM만 쓰면 4.21점 낮았으니, 기본 도구와 함께 쓰세요.

### 참고 — 다른 시스템의 발표 점수와 나란히

<p align="center">
  <img src="docs/assets/readme/chart-external-2wiki.ko.webp" alt="2WikiMultiHopQA 1,000문항에서 앞 5개 안에 든 근거의 비율. 여러 번 나눠 찾는 방식은 KM 다시 찾기 + 순위 다시 매기기 97.85퍼센트(직접 측정)와 IRCoT + HippoRAG 93.9(논문 발표). 한 번 찾는 방식은 HippoRAG 2 90.4, NV-Embed-v2 76.5, KM 한 번 검색 71.7(직접 측정), RAPTOR 66.2. 모델과 검색 횟수가 서로 달라 순위가 아니라 참고용이다. 한 번 찾는 방식의 HippoRAG 2, NV-Embed-v2, RAPTOR는 공개된 평가 코드의 기본 설정으로 본 것이에요. 1,000문항 가운데 41문항은 KM 설정을 고를 때 쓴 것과 겹쳐요." width="400" align="top">
  <img src="docs/assets/readme/chart-external-miracl.ko.webp" alt="MIRACL 한국어 213문항의 nDCG@10. KM 시험 구성 0.762(직접 측정), KURE-v3 0.749(제작자 발표, 질문 수가 같은지 확인하지 못함), BGE-M3 세 방식 합침 0.721, BGE-M3 0.699, mE5-large 0.665(논문 발표). KM만 순위를 다시 매겼다. BGE-M3는 MIRACL로도 학습해 이 시험에서 유리할 수 있다. KURE-v3는 질문 수와 문단 범위가 같은지 확인하지 못했어요." width="400" align="top">
</p>

여러 문서를 이어야 하는 공개 시험이에요. 다시 찾으며 순위도 다시 매기면 필요한 근거의 97.85%가 앞 5개에 들었고, 한 번만 찾으면 71.7%로 여러 방식보다 낮았어요.

한국어 문단 찾기 213문항에서 0.762였어요. 순위를 다시 매긴 것은 KM 시험 구성뿐이에요.

순위표가 아니에요. 다른 줄은 논문과 제작자가 발표한 값이고, 모델과 검색 횟수가 서로 달라요. 위의 94.0%는 근거를 모두 찾은 질문의 비율이라 97.85%와 이어서 비교하지 않아요. HippoRAG 2, NV-Embed-v2, RAPTOR가 한 번 찾은 값이라는 것은 공개된 평가 코드의 기본 설정으로 본 거예요. 논문 본문에는 적혀 있지 않아요. KURE-v3는 질문 수와 문단 범위가 우리 시험과 같은지 확인하지 못했어요. 2WikiMultiHopQA 1,000문항 가운데 41문항은 KM의 설정을 고를 때 쓴 문항과 겹쳐요.

자세한 시험 조건과 출처는 [벤치 결과 자세히 보기](docs/benchmarks.ko.md#6-다른-시스템의-공개-점수와-나란히-보기)에 있어요.

<details>
<summary><b>더 잰 것 보기 (긴 대화 기억 · 내 PC 색인 속도)</b></summary>

| 시험 | 결과 |
|---|---|
| 긴 대화 기억 공개 시험(LongMemEval-S · 500문항) | AI에 넣는 글을 약 11만 5천 토큰에서 약 1만 토큰으로 줄이고 정확도 93.6%(통째로 넣으면 96.4~97.0%) |
| 내 PC 색인(노트 23,839장 · 맥) | 만드는 데 약 4분 28초, 낱말을 찾는 데 0.47밀리초(중앙값), 파일 크기 443MB |

<sub>시험마다 볼트, 질문, 채점 방법이 달라 서로 이어서 비교하지 않아요. KM의 기본 모델과 설정은 시험 때와 달라서 결과가 다를 수 있어요. 같은 모델로 바꾸는 법, 조건, 한계는 [벤치 결과 자세히 보기](docs/benchmarks.ko.md)에 모두 적었어요.</sub>

</details>

---

## 프로젝트에 저장

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-5-project-save-phone.ko.webp">
    <img src="docs/assets/readme/step-5-project-save.ko.webp" alt="5단계 프로젝트에 저장. 시키면 노트들을 다시 읽어 프로젝트 폴더에 종합 노트를 새로 써요." width="100%">
  </picture>
</p>

«볼트에 있는 모임 노트들을 종합해서 프로젝트 폴더에 노트 한 장으로 저장해 줘»처럼 부탁하면 흩어진 노트들을 모아 «다음 달 모임 준비» 같은 새 노트 한 장으로 정리하고 근거 링크를 함께 남겨요.

화면에 나온 답을 그대로 버튼 하나로 저장하는 전용 명령은 2.0.4에 아직 없어요.

---

## 색인과 정리

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-6-index-organize-phone.ko.webp">
    <img src="docs/assets/readme/step-6-index-organize.ko.webp" alt="6단계 색인과 정리. 시키면 내 PC 색인과 그래프 색인을 지어요. 폴더와 링크는 정리 계획서를 먼저 만들고, 따로 시키면 계획대로 정리해요." width="100%">
  </picture>
</p>

KM으로 새 노트를 저장하면 이미 만들어 둔 내 PC 색인만 저절로 새로 고치고, 폴더 목차 노트(MOC)에 한 줄을 보태요. 그래프 색인은 `/km:tofugraph build`로 따로 짓고, 볼트 전체 구조 정리는 `/km:reform plan`으로 계획서만 먼저 만든 뒤 확인을 거쳐 `/km:reform apply <계획서>`로 실행해요(실행할 때 git 태그를 남겨요).

되돌리면 정리를 시작한 뒤에 쓴 것도 사라져요. 뺀 폴더는 비밀 보호 기능이 아니에요. Claude에게 직접 열라고 하면 열려요.

---

## 찾아서 활용

<p align="center">
  <picture>
    <source media="(max-width: 640px)" srcset="docs/assets/readme/step-7-reuse-phone.ko.webp">
    <img src="docs/assets/readme/step-7-reuse.ko.webp" alt="7단계 찾아서 활용. 5단계에서 저장한 노트를 다음 질문의 근거로 쓸 수 있고, 2단계로 돌아가요." width="100%">
  </picture>
</p>

프로젝트에 저장해 둔 모임 준비 노트는 새 창에서 다음 질문을 물을 때 근거 노트로 찾을 수 있어요(아직 색인에 없으면 최근에 고친 노트로 함께 나올 수 있어요). 메모 한 장에서 시작한 자료가 새 노트, 모임 준비 노트, 다음 작업의 근거로 이어지며 한 바퀴가 닫혀요.

---

## 명령 한눈에 보기

명령어를 외우지 않아도 돼요. «볼트», «내 노트» 같은 말을 넣어 부탁하면(예: «이 글 볼트에 저장해 줘») 알맞은 `/km:` 명령 하나를 Claude에게 권해요. 여러 노트를 한꺼번에 만들거나 바꾸는 `/km:bulk`와 `/km:reform`은 계획을 먼저 보여 주고 확인을 받아요.

### 매일 쓰는 것

| 명령 | 하는 일 | 예시 |
|---|---|---|
| `/km:search` | 볼트에서 질문에 맞는 노트를 찾아 답과 출처를 보여 줘요 | `/km:search MCP란?` |
| `/km:search-q` · `-d` · `-w` | 빠른(3개) · 깊은(8개) · 넓은(20개) 모드를 고정해 찾아요 | `/km:search-d 프롬프트 기법 비교` |
| `/km:knowledge-manager` | 링크·PDF·영상·한글 문서를 노트로 만들어 저장해요 | `/km:knowledge-manager <링크>` |

<details>
<summary><b>가끔 쓰는 것 · 관리 명령 보기</b></summary>

#### 가끔 쓰는 것

| 명령 | 하는 일 | 예시 |
|---|---|---|
| `/km:bulk` | 폴더째 들어 있는 자료(`.md`·`.txt`·`.pdf`)를 한 번에 노트로 넣어요 | `/km:bulk ~/자료 --plan` |
| `/km:interview` | 「내 볼트를 어떻게 짜야 하나」 15분 대화 상담 → 설계 문서 1장 | `/km:interview` |
| `/km:reform` | 폴더 이동·노트 머리말·링크를 한꺼번에 정리해요(계획서 먼저) | `/km:reform plan` |
| `/km:tiro` | AI 회의록 서비스 티로(Tiro)의 요약·전사 기록을 볼트로 가져와요([안내](docs/tiro-import.md)) | `/km:tiro setup` |

#### 관리

| 명령 | 하는 일 | 예시 |
|---|---|---|
| `/km:setup` | 처음 한 번, 볼트 경로·도구·프로필을 설정해요 | `/km:setup` |
| `/km:index` | 서버 없이 쓰는 로컬 본문 색인(SQLite)을 관리하고 뺄 폴더를 정해요 | `/km:index status` |
| `/km:tofugraph` | 선택형 검색 서버(GraphRAG)를 설치·점검·수리해요 | `/km:tofugraph` |
| `/km:km-update` | 새 버전으로 올리는 명령을 알려 주고 클론 환경 설정을 유지해요 | `/km:km-update` |

</details>

---

## 깔기 전에 많이 묻는 것

- **Claude Code만으로도 찾는데 왜 쓰나요?**  
  저장할 때 태그와 링크를 붙여 두고, 찾을 때는 목차와 색인으로 먼저 추려요. 답 점수가 더 높다고는 말하지 않아요. 시험에서는 비슷했고, 내려받는 KM만 따로 잰 값은 아직 없어요.
- **내 노트가 밖으로 나가나요?**  
  노트와 색인 파일은 내 컴퓨터에 남아요. 다만 Claude가 답하려고 읽은 노트 내용은 Claude에게 전달돼요. 검색 서버 찾기를 끄지 않았다면 KM이 검색 서버를 쓸 때 질문 글을 그 서버로 보내요. 주소는 설정, 환경변수 `GRAPHRAG_API_URL`, 내 컴퓨터의 기본 주소 차례로 정해져요. 정해진 주소가 다른 컴퓨터의 것이면 질문 글도 그 컴퓨터로 가요. 서버 찾기를 끄면 KM의 검색 절차는 서버에 요청하지 않아요.
- **Obsidian이 꼭 있어야 하나요?**  
  없어도 돼요. 설치할 때 일반 폴더를 고르면 돼요.
- **답이 얼마나 걸리나요?**  
  볼트와 질문에 따라 달라요. 위 실제 화면은 1분 2초였고, 대부분은 Claude가 노트를 읽고 답을 쓰는 시간이에요.

---

## 알고 쓰기 (안전과 한계)

KM을 안전하게 쓰시려면 아래 여덟 가지를 먼저 알고 시작하시는 게 좋아요.

- **2.0.2 이하를 쓰고 있다면 먼저 업데이트하세요**: 볼트를 정리할 때 노트가 사라질 수 있던 문제를 2.0.3에서 고쳤어요. 방법은 [설치와 업데이트](docs/guide.ko.md#설치와-업데이트)에 있어요(저장소를 클론해 쓴다면 [클론 환경 업데이트](docs/guide.ko.md#클론-환경-업데이트)).
- **볼트 정리 전 커밋 필수**: `/km:reform apply`와 볼트를 크게 다시 짜는 정리는 git으로 관리되고 커밋이 끝난 볼트에서만 시작해요. 노트 몇 개를 옮겨 달라고 말로 부탁할 때는 이 확인이 없으니 먼저 커밋해 두세요. 정리하는 동안에는 노트를 고치지 마세요(되돌릴 때 함께 사라져요).
- **뺀 폴더는 비밀 보호 기능이 아니에요**: `/km:index exclude`로 뺀 폴더는 KM의 검색·저장·색인·지도에서 빠지지만, Claude에게 그 폴더 파일을 직접 열라고 하면 열려요. 연결 점검, 문법 점검, `/km:reform`도 뺀 폴더를 함께 봐서 노트 이름이 나올 수 있어요.
- **토큰이 든 파일은 커밋하지 마세요**: 노션 토큰을 적은 `km-config.json`과 사본, `.mcp.json`은 `.gitignore`에 적고 git에서 빼 두세요. 자세한 절차는 [토큰 파일 관리 안내](docs/guide.ko.md#토큰-파일-관리)를 보세요.
- **지난 대화 찾기(`memory-bank`)는 이 컴퓨터의 대화를 모두 읽어 사본을 만들어요**: 선택 설치 플러그인이며, 설치하면 이 컴퓨터의 Claude Code 대화를 모두 읽어 별도 색인 사본을 만들어요. 설치 전에 이 점을 먼저 알아 두세요.
- **검색 서버는 선택이에요**: 검색 서버(`/km:tofugraph`) 없이도 로컬 본문 색인(SQLite FTS5)과 기본 검색으로 바로 쓸 수 있어요. 전용 그래픽카드 없이도 돌아가지만 설치하려면 Python 3.10 이상과 빈 디스크 5GB가 필요하고, 메모리가 8GB보다 적은 컴퓨터에서는 설치가 멈춰요. 켜 두면 메모리를 3.4~4.8GB쯤 쓰고 끌 때까지 거의 줄지 않으니 8GB 이하 컴퓨터에는 권하지 않아요(자세한 조건은 [검색 서버 안내](docs/guide.ko.md#kmtofugraph--검색-엔진graphrag-운영)).
- **Word·Excel·PowerPoint 파일을 새로 만들거나 고치려면 플러그인이 하나 더 필요해요**: KM은 이 문서들을 읽어서 노트로 저장해요. 파일을 만들거나 고치려면 Anthropic이 배포하는 document-skills 플러그인을 함께 설치하세요. Claude Code 대화 창에 `/plugin marketplace add anthropics/skills`와 `/plugin install document-skills@anthropic-agent-skills`를 한 줄씩 입력하면 돼요.
- **지원 환경**: macOS · Linux · Windows(WSL 권장 — 일부 Bash 스크립트는 Windows 네이티브 PowerShell에서 아직 검증하지 않았어요).

---

## 더 읽기

- **[자세한 사용 안내 · 개발자용 설정](docs/guide.ko.md)** — 명령별 옵션, 로컬 본문 색인, `memory-bank` 연동, `kordoc`, 문제 해결, 개발자 설정
- **[변경 기록 (CHANGELOG)](CHANGELOG.md)** — 버전별 변경 사항과 2.0.3 업데이트 주의
- **[벤치 결과 자세히 보기](docs/benchmarks.ko.md)** — 시험 조건, 표, 한계, 시험과 같은 모델로 쓰는 법
- **[로컬 본문 색인 안내](docs/body-fts-search.md)** — SQLite FTS5 색인 세부 옵션
- **[티로 회의 기록 가져오기](docs/tiro-import.md)** — `/km:tiro` 설정과 자동 가져오기

---

## 감사 인사

영감과 도구를 나누어 주신 분들께 감사드립니다.

- **강정석 대표님 ([schift.io](https://schift.io))**: 에이전트코리아 위키(akwiki)가 쓰는 검색 서비스 schift.io를 운영하시며, 강연과 대화에서 검색과 생성의 분리 · 원문과 가공 데이터의 구별 · 분류의 여백과 임베딩 경계 · 모델 출력 확률에 관한 깊은 통찰을 나누어 주셨습니다. (검색 서비스 [schift.io](https://schift.io)도 함께 살펴보시길 권합니다.)
- **딴짓하는 류주임 ([@chrisryugj](https://github.com/chrisryugj) · [kordoc](https://github.com/chrisryugj/kordoc), MIT)**: 한국어 실무 문서(HWP·HWPX·PDF)를 마크다운으로 변환하는 오픈소스 변환기 kordoc을 공개해 주셨습니다.
- **공냥이 ([@gongnyang](https://github.com/gongnyang) · [awesome-ai-infographics](https://github.com/gongnyang/awesome-ai-infographics), MIT)**: 강의와 문서에 쓸 수 있는 시각화 조각 모음을 공개해 주셨습니다. 이 README의 그래프 다섯 장은 그 조각에 KM의 자료를 넣어 만들었습니다.
- **공개 글·커뮤니티 논의로 영감을 얻은 분들**:
  - **AlexAI** ([opencrab.sh](https://opencrab.sh)) — 공개 논의에서 근거 채택 기준·탐색 깊이·인과 엄격성 관점 참고
  - **Hue** (개발자) — 모듈 역할 분리·설계 원칙 의견 참고
  - **이동규님** (에이전트코리아) — 커뮤니티 운영과 공개 논의 자리 마련
  - **@bear_dba** (Threads) — 로컬 LLM 위키 10편 공개 글의 머리말·수명주기·링크 점수 기본값 0.50 참고(KM 2.0 별칭 보조 색인의 가중치 0.5는 이 값을 가져온 것이 아니라 따로 설계했습니다)

> 위 내용은 참고한 서비스(schift.io) · 오픈소스 변환기(kordoc)와 시각화 모음(awesome-ai-infographics) · 공개 글 및 커뮤니티 논의에 대한 감사이며, KM 공동 설계는 아닙니다.

---

## 피드백 · 기여 · 라이선스

- **피드백**: 써 보고 안 된 점이나 바라는 점이 있으면 **[사용 피드백](https://github.com/treylom/knowledge-manager/issues/new?template=kit-feedback.yml)** 양식으로 이슈를 열어 주세요(GitHub 계정 필요 · 이메일·실명 불필요). 채택된 피드백은 PR·커밋과 CHANGELOG에 이슈 번호로 남깁니다([CONTRIBUTING.md](CONTRIBUTING.md)).
- **기여**: Fork → 브랜치 → 커밋 → Pull Request.
- **라이선스**: MIT License — 자유롭게 사용·수정·배포하세요. 다른 분이 만든 글 셋과 그림에 쓴 시각화 조각 모음의 출처와 사용 조건은 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)에 있어요.

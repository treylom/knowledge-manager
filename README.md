# Knowledge Manager

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/hero-dark.webp">
    <img src="docs/assets/readme/hero-light.webp" alt="글과 영상과 문서가 문을 지나 서로 이어진 노트가 되고, 질문하면 답으로 돌아오는 그림" width="100%">
  </picture>
</p>

**읽은 글·영상·PDF를 Obsidian 노트로 정리하고, 필요할 때 출처와 함께 되찾아 주는 Claude Code 플러그인이에요.**

[![Version](https://img.shields.io/github/v/release/treylom/knowledge-manager?label=version)](https://github.com/treylom/knowledge-manager/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Claude Code Plugin](https://img.shields.io/badge/Claude%20Code-Plugin-purple)](https://claude.com/blog/claude-code-plugins)
[![GitHub Stars](https://img.shields.io/github/stars/treylom/knowledge-manager?style=social)](https://github.com/treylom/knowledge-manager/stargazers)

**한국어** | [English](README.en.md)

**처음이세요?** [30초 설명](#30초-만에-이해하기) → [설치 세 줄](#설치-3줄) → [처음 해 볼 세 가지](#처음-해-볼-세-가지)  
**개발자이세요?** [개발자용 안내](docs/guide.ko.md#개발자용-안내) · [변경 기록](CHANGELOG.md) · [기여하기](CONTRIBUTING.md)

---

## 30초 만에 이해하기

링크와 문서를 폴더에 쌓아 두기만 하면, 막상 필요할 때 다시 찾기 어렵죠. Knowledge Manager(KM)는 정리와 검색을 한 흐름으로 묶어 줘요.

| 쓰기 전 | 쓰고 난 뒤 |
|---|---|
| 링크·PDF·영상이 여기저기 흩어져 있음 | 링크 하나를 건네면 요약·태그·관련 노트 연결까지 마친 노트로 저장해요 |
| 파일 이름을 까먹으면 검색이 막힘 | 노트 이름을 몰라도 질문으로 찾고, 어느 노트에서 나온 답인지 출처를 함께 보여 줘요 |
| 폴더를 한꺼번에 정리하려다 링크가 깨짐 | 계획서를 먼저 보고 확인한 뒤 정리하며, git 태그로 정리 전 상태로 되돌릴 수 있어요(정리를 시작한 뒤에 새로 쓰거나 고친 것은 함께 사라져요) |

**실제 화면이에요.** 팀 위키 운영 안내서(연습용 PDF)를 노트로 저장해 둔 볼트에 물었더니, 답과 함께 근거가 된 노트의 위치와 원문에 답이 없는 것까지 알려 줘요.

<p align="center">
  <img src="docs/assets/readme/screen-search.webp" alt="/km:search로 팀 위키의 끊어진 링크를 언제 몇 분 동안 점검하는지 물었을 때의 화면. 매주 금요일 오후 4시에 15분 동안이라는 답 아래에 원문에 답이 없는 것, 근거 노트 경로, 연결된 노트, 어떻게 찾았는지가 차례로 나온다." width="820">
</p>

<details>
<summary><b>이 노트가 저장될 때의 화면 보기</b></summary>

`/km:knowledge-manager 00-원본/샘플-팀-AI-위키-운영-안내서.pdf`를 실행한 결과예요. 새 노트를 만들고, 관련 노트에 링크를 달고, 볼트의 목차까지 고친 뒤 무엇을 바꿨는지 알려 줘요. 원본 PDF는 건드리지 않아요.

<p align="center">
  <img src="docs/assets/readme/screen-save.webp" alt="PDF를 노트 한 장으로 저장한 뒤의 화면. 노트에 담은 것, 만들거나 고친 파일의 표가 나온다." width="820">
</p>

</details>

<sub>KM 2.0.3 · Claude Opus 5.6 · 검색 서버 없이 연습 볼트에서 2026년 12월 23일에 실행했어요. 터미널의 글과 색을 그대로 그림으로 옮겼고, 필요한 부분만 잘라 담았어요. 답의 모양은 볼트와 질문에 따라 달라져요.</sub>

---

## 설치 (3줄)

Claude Code 안에서 아래 세 줄을 순서대로 실행하면 끝이에요.

```text
/plugin marketplace add treylom/knowledge-manager
/plugin install km@knowledge-manager
/km:setup
```

`/km:setup`이 볼트(vault — Obsidian이 노트를 모아 두는 폴더) 경로, 도구 연결, 간단한 프로필 인터뷰를 차례로 안내해요.
- **볼트 경로를 모르면**: Obsidian 앱 → 좌측 하단 ⚙️(설정) → 「파일 및 링크」 → 상단 「Vault 경로」를 복사하세요. Windows는 역슬래시(`\`) 대신 슬래시(`/`)로 적어요(`C:/Users/...`).
- 업데이트 방법은 [설치와 업데이트](docs/guide.ko.md#설치와-업데이트)에, 플러그인 없이 저장소를 클론해 쓰는 방법은 [개발자용 안내](docs/guide.ko.md#저장소-클론-및-프로젝트-직접-설치)에 있어요.

### 처음 해 볼 세 가지

설치가 끝났다면 바로 아래 순서대로 시험해 보세요.

1. **노트 하나 저장하기**: `/km:knowledge-manager <읽고 싶은 글의 링크>`
2. **질문 하나 해 보기**: `/km:search <저장한 글의 주제>`
3. **결과 확인하기**: 답변 아래에 붙은 출처 노트 경로와 마지막 줄 `검색: <검색 방식>`을 확인해요.

---

## 무엇을 해 주나요

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/readme/icon-note.webp" alt="" width="96"><br>
      <strong>1. 노트로 정리</strong><br>
      웹 글·YouTube·Threads·PDF·Office 문서를 요약하고 태그와 관련 노트 링크까지 붙여 저장해요.<br>
      <code>/km:knowledge-manager https://example.com/article</code>
    </td>
    <td width="50%">
      <img src="docs/assets/readme/icon-search.webp" alt="" width="96"><br>
      <strong>2. 출처와 함께 찾기</strong><br>
      질문 모양에 따라 빠른·깊은·넓은 검색을 골라 답과 근거 노트 경로를 함께 보여 줘요.<br>
      <code>/km:search 프롬프트 엔지니어링 기법 비교</code>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/readme/icon-folder.webp" alt="" width="96"><br>
      <strong>3. 폴더째 넣기</strong><br>
      폴더에 쌓인 <code>.md</code>·<code>.txt</code>·<code>.pdf</code> 자료를 계획 표로 먼저 보여 준 뒤 한꺼번에 노트로 만들어요.<br>
      <code>/km:bulk ~/자료폴더 --plan</code>
    </td>
    <td width="50%">
      <img src="docs/assets/readme/icon-document.webp" alt="" width="96"><br>
      <strong>4. 한글(HWP)과 PDF</strong><br>
      한글(HWP·HWPX)과 PDF, 복잡한 표 문서를 <code>kordoc</code>으로 마크다운 변환해 정리해요(스캔 문서의 글자 인식(OCR) 포함).<br>
      <code>/km:knowledge-manager /path/to/document.hwp</code>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/readme/icon-rollback.webp" alt="" width="96"><br>
      <strong>5. 볼트 정리와 되돌리기</strong><br>
      폴더 이동·노트 머리말(프론트매터)·링크 정리를 계획서로 먼저 확인하고, 실행 전 git 태그를 남겨 되돌릴 수 있어요.<br>
      <code>/km:reform plan</code>
    </td>
    <td width="50%">
      <img src="docs/assets/readme/icon-conversation.webp" alt="" width="96"><br>
      <strong>6. 지난 대화도 함께 찾기 (선택)</strong><br>
      별도 <code>memory-bank</code> 플러그인을 켜 두면 노트뿐 아니라 Claude Code와 나눈 지난 대화도 함께 찾아요. 이 컴퓨터의 대화를 모두 읽어 사본을 만드니 <a href="docs/guide.ko.md#지난-대화도-같이-찾기선택--다른-플러그인">설치하기 전에 알아 둘 것</a>을 먼저 읽어 주세요.<br>
      <code>/km:search 지난번에 정한 폴더 규칙은?</code>
    </td>
  </tr>
</table>

---

## 어떻게 돌아가나요

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-flow-still.ko.webp">
    <img src="docs/assets/readme/scene-flow.ko.svg" alt="자료 하나가 답이 되기까지의 다섯 층. 웹 글·YouTube·Threads, PDF·한글·Office, 자료 폴더를 넣으면 요약하고 태그를 달고, 중복·모순·누락을 점검하고, 관련 노트와 잇는다. 새 노트는 마크다운 파일 그대로 내 Obsidian 볼트에 남고, 내 PC 색인과 노트 사이 링크, 선택으로 켜는 검색 서버로 다시 찾아 답과 출처 노트를 낸다" width="100%">
  </picture>
</p>

노트는 모두 내 컴퓨터의 마크다운 파일로 남아요. KM을 지워도 노트는 그대로예요.

---

## 어떻게 찾나요

볼트가 커지면 파일 이름이나 낱말 하나만으로는 원하는 노트를 찾기 어려워요. KM은 한 가지 검색에만 기대지 않고 여러 단계(티어)로 나눠 찾은 뒤, 노트 원문을 읽고 답해요.

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-tiers-still.ko.webp">
    <img src="docs/assets/readme/scene-tiers.ko.svg" alt="환불은 언제까지 되나요라는 질문 하나가 세 티어로 갈라지는 그림. 티어 0은 Claude Code와 나눈 지난 대화(선택)로, 찾은 것을 따로 보여 준다. 티어 1 검색 서버(선택)는 뜻으로 비교하고 낱말도 함께 찾고, 티어 2 내 PC 색인(기본)은 목차, 낱말, 링크, 최근 노트를 본다. 티어 1과 2가 찾은 노트를 모아 원문을 읽고 답과 출처를 낸다" width="100%">
  </picture>
</p>

| 단계 | 무엇으로 찾나요 | 필요한 것 |
|---|---|---|
| **티어 0 · 지난 대화** | Claude Code와 나눈 지난 대화를 찾아 노트와 섞지 않고 따로 보여 줘요 | 선택 · [memory-bank](docs/guide.ko.md#지난-대화도-같이-찾기선택--다른-플러그인) |
| **티어 1 · 검색 서버** | 노트의 제목, 태그, 앞부분을 뜻으로 비교하고 낱말도 함께 찾아요. 링크와 태그로 만든 관계는 보조로 써요 | 선택 · `/km:tofugraph` |
| **티어 2 · 내 PC 색인** | 목차, 본문 낱말, 찾은 노트와 바로 이어진 노트, 최근에 고친 노트를 함께 봐요 | **기본** · `/km:setup`에서 색인 만들기 |
| **티어 3 · 4 · 마지막 수단** | 앞 단계에서 못 찾으면 Obsidian 연결(MCP)과 일반 파일 글자 찾기로 넘어가요 | 자동(Obsidian 연결은 설정했을 때) |

### 기본 · 내 PC 색인(티어 2): 서버 없이도 네 가지 방법으로 찾아요

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-four-still.ko.webp">
    <img src="docs/assets/readme/scene-four.ko.svg" alt="내 PC 색인이 노트를 찾는 네 가지 방법. 목차 노트에서 주제부터 짚고, 본문에서 낱말이 든 노트를 찾고, 링크를 한 칸 따라 이어진 노트로 넘어가고, 방금 고쳐 아직 색인에 없는 노트도 본다" width="100%">
  </picture>
</p>

낱말 하나만 찾고 끝내지 않아요. 목차 노트에서 주제부터 짚고, 본문에서 낱말을 찾은 뒤, 찾은 노트에 걸린 링크를 한 칸 더 따라가요. 방금 고쳐 아직 색인에 들어가지 않은 노트도 함께 봐요.

### 선택 · 검색 서버(티어 1): 낱말이 달라도 뜻으로 찾아요

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-meaning-still.ko.webp">
    <img src="docs/assets/readme/scene-meaning.ko.svg" alt="뜻이 가까울수록 가까이 놓인 노트의 우주. 환불은 언제까지 되나요라는 질문이 겹치는 낱말이 없는 결제 취소 기한 노트 바로 옆에 내려앉고, 워크숍 기록과 팀 위키 안내서는 멀리 있다" width="100%">
  </picture>
</p>

검색 서버를 켜면 «환불»이라고 물어도 «결제 취소»라고 적어 둔 노트를 후보로 올릴 수 있어요. 깊은 검색에서는 내 PC 색인의 순위와 서버의 순위를 합치고, 빠른 검색에서는 내 PC 결과 뒤에 서버가 찾은 노트를 덧붙여요. 그래서 한쪽이 놓친 노트를 다른 쪽이 메워 줄 수 있어요.

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-merge-still.ko.webp">
    <img src="docs/assets/readme/scene-merge.ko.svg" alt="깊은 검색에서 검색 서버를 켰을 때 두 순위를 합치는 예시. 내 PC 색인 순위의 노트 다섯 장과 검색 서버 순위의 노트 다섯 장 가운데 두 장이 겹쳐, 합친 순위 하나에 여덟 장이 놓이고 원문을 8장까지 읽는다" width="100%">
  </picture>
</p>

이 그림은 검색 서버만 켰을 때의 순서 예시예요. 아래의 «읽고 다시 찾기»까지 설정하면 서버가 찾은 앞 5장을 먼저 놓아요.

### 읽고 다시 찾기: 깊은 검색에 더하는 기능

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/readme/scene-again-still.ko.webp">
    <img src="docs/assets/readme/scene-again.ko.svg" alt="워크숍 장소를 추천한 사람은 어느 팀인가요라는 질문의 예시. 1차 검색에서 워크숍 기록을 읽어 장소를 추천한 민지라는 단서를 얻고, 2차 검색에서 민지 팀을 찾아 디자인팀이라고 답한다. 설정을 마친 깊은 검색과 넓은 검색에서 돌아간다" width="100%">
  </picture>
</p>

답이 노트 두 장에 나뉘어 있으면 한 번 검색해서는 끝까지 닿지 못해요. 이럴 때는 먼저 찾은 노트를 읽고, 거기서 얻은 단서로 새 검색어를 만들어 다시 찾아요.

깊은 검색(`/km:search-d`)은 서버 없이도 노트를 8장까지 읽어요. 여기에 검색 서버를 켜고, 순위를 매기는 모델을 `KURE-Reranker-nano`로 고르고, 새 검색어를 만드는 데 동의하면 «읽고 다시 찾기»까지 돌아요([설정하는 법](docs/benchmarks.ko.md#시험과-같은-모델로-쓰려면)). 이때 새 검색어를 만들려고 노트 앞부분을 Claude에게 보내요. 넓은 검색(`/km:search-w`)에서도 같은 조건으로 돌아요. 노트가 50개 이하인 볼트에서는 이 단계를 건너뛰어요.

---

## 직접 재 봤어요 (벤치 결과)

좋다고 말하기 전에 직접 재 봤어요. 효과가 크게 난 곳과 차이를 가르지 못한 곳을 나란히 적어요.

### 비슷한 점수를 더 적은 호출로 냈어요

<p align="center">
  <img src="docs/assets/readme/chart-less-work.ko.webp" alt="Claude Code 기본 도구와 KM 시험 구성을 비교한 막대그래프. 답 점수 88.71과 88.26, 도구 호출 1,115회와 718회, 누적 입력 토큰 5,164만과 3,877만" width="100%">
</p>

노트 23,839장이 든 실제 볼트에서 질문 96개를 물었어요. Claude Code의 기본 도구만 쓴 쪽과 답 점수는 비슷했지만(통계로는 차이를 가를 수 없어요), 도구 호출은 36%, 누적 입력 토큰은 25% 적었어요. 답 점수는 꼭 들어가야 할 사실을 맞힌 비율이고, 답에 섞인 틀린 내용은 점수에서 빼지 않았어요. 누적 입력 토큰은 AI가 도구를 부를 때마다 앞선 대화가 되풀이해 들어가는 양까지 모두 더한 값이고, 새로 들어간 글만 세면 두 쪽이 비슷했어요. KM 쪽은 낱말 색인에 검색 모델과 순위 모델을 더한 시험용 구성이고, 기본 도구도 함께 썼어요. 지금 내려받는 KM에는 들어 있지 않은 구성이에요.

### 여러 문서를 이어야 하는 질문에서 크게 올랐어요

<p align="center">
  <img src="docs/assets/readme/chart-deep-search.ko.webp" alt="한 번 검색과 읽고 다시 찾기(순위 다시 매기기 포함)를 비교한 막대그래프. 앞 5개 안에 근거를 모두 찾은 질문 26.9퍼센트와 94.0퍼센트, 정답과 정확히 일치한 답 27.2퍼센트와 71.6퍼센트" width="100%">
</p>

위키 문단 599만 개에서 답을 찾는 공개 시험(2WikiMultiHopQA) 250문항이에요. 한 번만 검색했을 때는 필요한 근거를 앞 5개 안에 모두 찾은 질문이 26.9%였어요. 읽고 다시 찾으면서 단계마다 순위 모델로 다시 줄 세우니 94.0%까지 올랐어요. 시험용 설정의 값이에요.

### 어려운 질문일수록 검색 서버가 힘을 보탰어요

<p align="center">
  <img src="docs/assets/readme/chart-hard-questions.ko.webp" alt="내 PC 색인만 쓸 때와 검색 서버를 더했을 때의 답 점수 막대그래프. 쉬움 76.67과 73.33, 보통 35.36과 53.85, 어려움 4.70과 38.31" width="100%">
</p>

따로 만든 실제 볼트 시험 120문항을 내 PC 색인이 찾은 근거 수로 쉬움, 보통, 어려움으로 나눴어요. 내 PC 색인이 근거를 하나도 못 찾던 어려운 질문은 검색 서버를 더하자 4.70점에서 38.31점으로 크게 올랐어요. 반면 원래 잘 찾던 쉬운 질문은 76.67점에서 73.33점으로 조금 내려갔어요. 그래서 내 PC 색인으로 가볍게 시작하고, 찾는 노트가 자주 안 나올 때 검색 서버를 켜는 것을 권해요.

### 다른 시스템의 공개 점수와 나란히 놓아 봤어요

<p align="center">
  <img src="docs/assets/readme/chart-external-2wiki.ko.webp" alt="2WikiMultiHopQA 1,000문항에서 앞 5개 안에 든 근거의 비율. KM 다시 찾고 줄 세움 97.85퍼센트, IRCoT와 HippoRAG 93.9, HippoRAG 2 90.4, NV-Embed-v2 76.5, KM 한 번 검색 71.7, RAPTOR 66.2" width="100%">
</p>

**여러 문서를 이어야 하는 질문**(2WikiMultiHopQA 1,000문항 · 문단 6,119개)에서 KM이 읽고 다시 찾으며 단계마다 순위를 다시 매기니, 필요한 근거의 97.85%가 앞 5개 안에 들어왔어요. 순위를 다시 매기지 않고 한 번만 찾았을 때는 71.7%로, 여러 외부 방식보다 낮았어요. 위의 94.0%는 근거를 빠짐없이 찾은 «질문»의 비율이고, 여기 97.85%는 질문마다 필요한 «근거» 가운데 찾은 비율의 평균이에요. 찾는 문단 수도 달라서 두 숫자는 이어서 비교하지 않아요.

<p align="center">
  <img src="docs/assets/readme/chart-external-miracl.ko.webp" alt="MIRACL 한국어 213문항의 nDCG@10. KM 시험 구성 0.762, KURE-v3 0.749, BGE-M3 세 방식 합침 0.721, BGE-M3 0.699, mE5-large 0.665" width="100%">
</p>

**한국어 문단 찾기**(MIRACL 한국어 213문항)에서는 순위를 다시 매긴 KM의 시험 구성이 0.762(nDCG@10 · 1에 가까울수록 정답이 앞에 있어요)였어요. 나머지는 순위를 다시 매기지 않은 모델들의 공개 점수예요. KURE-v3는 제작자 발표값이라 시험 조건이 같은지 확인하지 못했어요.

<sub>외부 점수는 각 논문과 제작자가 발표한 값이고, KM과 모델·검색 횟수가 달라요. 우열을 가리는 순위표가 아니라 어디쯤인지 보는 참고로 읽어 주세요. 출처와 다른 조건은 [벤치 결과 자세히 보기](docs/benchmarks.ko.md#6-다른-시스템의-공개-점수와-나란히-보기)에 있어요.</sub>

### 더 잰 것

| 시험 | 결과 |
|---|---|
| 긴 대화 기억 공개 시험(LongMemEval-S · 500문항) | AI에 넣는 글을 약 11만 5천 토큰에서 약 1만 토큰으로 줄이고 정확도 93.6%(통째로 넣으면 96.4~97.0%) |
| 내 PC 색인(노트 23,839장 · 맥) | 만드는 데 약 4분 28초, 낱말을 찾는 데 0.47밀리초(중앙값), 파일 크기 443MB |

<sub>시험마다 볼트, 질문, 채점 방법이 달라 서로 이어서 비교하지 않아요. KM의 기본 모델과 설정은 시험 때와 달라서 결과가 다를 수 있어요. 같은 모델로 바꾸는 법, 조건, 한계는 [벤치 결과 자세히 보기](docs/benchmarks.ko.md)에 모두 적었어요.</sub>

---

## KM이 다른 점

- **서버 없이 바로 시작해요.** 내 PC 색인만으로 가볍게 찾고, 필요할 때만 검색 서버를 더해요.
- **한 방법이 놓친 노트를 다른 방법이 채워요.** 낱말과 뜻으로 찾은 순위를 합치고, 목차와 링크로 찾은 노트를 후보로 더해요.
- **읽고 나서 다시 찾아요.** 첫 노트에서 단서를 얻어 다음 노트까지 이어서 찾아요(«읽고 다시 찾기»를 설정했을 때).
- **어디서 나온 답인지 보여 줘요.** 원문을 읽고 답하며, 출처 노트와 찾은 방식을 함께 적어요.
- **노트는 언제나 내 것으로 남아요.** 마크다운 파일 그대로 내 컴퓨터에 있고, KM을 지워도 그대로예요.
- **안 된 결과도 숨기지 않아요.** 차이를 가르지 못한 결과와 한계를 같은 자리에 적어요.

---

## 명령 한눈에 보기

명령어를 외우지 않아도 돼요. «볼트», «내 노트» 같은 말을 넣어 부탁하면(예: «이 글 볼트에 저장해 줘») 알맞은 `/km:` 명령 하나를 Claude에게 권해요. 여러 노트를 한꺼번에 만들거나 바꾸는 `/km:bulk`와 `/km:reform`은 계획을 먼저 보여 주고 확인을 받아요.

### 매일 쓰는 것

| 명령 | 하는 일 | 예시 |
|---|---|---|
| `/km:search` | 볼트에서 질문에 맞는 노트를 찾아 답과 출처를 보여 줘요 | `/km:search MCP란?` |
| `/km:search-q` · `-d` · `-w` | 빠른(3개) · 깊은(8개) · 넓은(20개) 모드를 고정해 찾아요 | `/km:search-d 프롬프트 기법 비교` |
| `/km:knowledge-manager` | 링크·PDF·영상·한글 문서를 노트로 만들어 저장해요 | `/km:knowledge-manager <링크>` |

### 가끔 쓰는 것

| 명령 | 하는 일 | 예시 |
|---|---|---|
| `/km:bulk` | 폴더째 들어 있는 자료(`.md`·`.txt`·`.pdf`)를 한 번에 노트로 넣어요 | `/km:bulk ~/자료 --plan` |
| `/km:interview` | 「내 볼트를 어떻게 짜야 하나」 15분 대화 상담 → 설계 문서 1장 | `/km:interview` |
| `/km:reform` | 폴더 이동·노트 머리말·링크를 한꺼번에 정리해요(계획서 먼저) | `/km:reform plan` |
| `/km:tiro` | AI 회의록 서비스 티로(Tiro)의 요약·전사 기록을 볼트로 가져와요([안내](docs/tiro-import.md)) | `/km:tiro setup` |

### 관리

| 명령 | 하는 일 | 예시 |
|---|---|---|
| `/km:setup` | 처음 한 번, 볼트 경로·도구·프로필을 설정해요 | `/km:setup` |
| `/km:index` | 서버 없이 쓰는 로컬 본문 색인(SQLite)을 관리하고 뺄 폴더를 정해요 | `/km:index status` |
| `/km:tofugraph` | 선택형 검색 서버(GraphRAG)를 설치·점검·수리해요 | `/km:tofugraph` |
| `/km:km-update` | 새 버전으로 올리는 명령을 알려 주고 클론 환경 설정을 유지해요 | `/km:km-update` |

---

## 알고 쓰기 (안전과 한계)

KM을 안전하게 쓰시려면 아래 일곱 가지를 먼저 알고 시작하시는 게 좋아요.

- **2.0.2 이하를 쓰고 있다면 먼저 업데이트하세요**: 볼트를 정리할 때 노트가 사라질 수 있던 문제를 2.0.3에서 고쳤어요. 방법은 [설치와 업데이트](docs/guide.ko.md#설치와-업데이트)에 있어요(저장소를 클론해 쓴다면 [클론 환경 업데이트](docs/guide.ko.md#클론-환경-업데이트)).
- **볼트 정리 전 커밋 필수**: `/km:reform apply`와 볼트를 크게 다시 짜는 정리는 git으로 관리되고 커밋이 끝난 볼트에서만 시작해요. 노트 몇 개를 옮겨 달라고 말로 부탁할 때는 이 확인이 없으니 먼저 커밋해 두세요. 정리하는 동안에는 노트를 고치지 마세요(되돌릴 때 함께 사라져요).
- **뺀 폴더는 비밀 보호 기능이 아니에요**: `/km:index exclude`로 뺀 폴더는 KM의 검색·저장·색인·지도에서 빠지지만, Claude에게 그 폴더 파일을 직접 열라고 하면 열려요. 연결 점검, 문법 점검, `/km:reform`도 뺀 폴더를 함께 봐서 노트 이름이 나올 수 있어요.
- **토큰이 든 파일은 커밋하지 마세요**: 노션 토큰을 적은 `km-config.json`과 사본, `.mcp.json`은 `.gitignore`에 적고 git에서 빼 두세요. 자세한 절차는 [토큰 파일 관리 안내](docs/guide.ko.md#토큰-파일-관리)를 보세요.
- **검색 서버는 선택이에요**: 검색 서버(`/km:tofugraph`) 없이도 로컬 본문 색인(SQLite FTS5)과 기본 검색으로 바로 쓸 수 있어요. 검색 서버를 설치하려면 Python 3.10 이상과 빈 디스크 5GB가 필요해요. 메모리가 8GB보다 적으면 설치가 멈추고, 켜 두는 동안 메모리를 많이 써서 8GB 컴퓨터에도 권하지 않아요. 그럴 때는 검색 서버 없이 쓰세요. 전용 그래픽카드가 없어도 돼요. 없으면 일반 메모리(RAM)에서 돌고, 맥에서는 내장 GPU가 같은 메모리를 함께 써요. NVIDIA 그래픽카드가 있으면 그래픽카드 메모리(VRAM)를 쓸 수 있는데, 얼마나 쓰는지는 아직 재지 않았어요. 켜 두면 메모리를 3.4GB쯤 쓰고, 깊은 검색을 쓰면 4.8GB쯤까지 늘어나며 서버를 끌 때까지 거의 줄지 않아요(기본 모델 · 노트 1,000개 볼트 · 맥에서 잰 값). 노트가 많으면 더 쓸 수 있고, 다른 모델을 고르면 색인을 만들 때 훨씬 더 쓸 수 있어요. 자세한 내용은 [검색 서버 안내](docs/guide.ko.md#kmtofugraph--검색-엔진graphrag-운영)에 있어요.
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
- **공냥이 ([@gongnyang](https://github.com/gongnyang) · [awesome-ai-infographics](https://github.com/gongnyang/awesome-ai-infographics), MIT)**: 강의와 문서에 쓸 수 있는 시각화 조각 모음을 공개해 주셨습니다. 이 README의 «낱말이 달라도 뜻으로 찾을 수 있어요»와 «두 순위를 합쳐 빈 곳을 메워요» 그림은 그 구도를 참고해 새로 그렸습니다.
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
- **라이선스**: MIT License — 자유롭게 사용·수정·배포하세요. 다른 분이 만든 글 셋의 출처와 사용 조건은 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)에 있어요.

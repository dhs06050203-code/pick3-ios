# Pick3 — 심플하지만 파워풀한 AI 퀀트 투자도우미 iOS 앱

**Pick3**는 국내주식(KOSPI/KOSDAQ), 미국주식(S&P 500/NASDAQ), 코인(주요 유동성 암호화폐) 총 80개 유동성 유니버스에서 **가장 확신도 높은 딱 3개 종목만 선별**해 **매수추천가격 · 보유기간 · 매도시점**을 한눈에 보여주는 iOS 투자 도우미 앱입니다.

---

## 핵심 아키텍처

```
pick3/
├── backend/                 # Python 3.12 + FastAPI + 퀀트/ML 추천 엔진
│   ├── app/
│   │   ├── config.py        # 국내·미국·코인 80개 유동성 유니버스 & 하이퍼파라미터
│   │   ├── schemas.py       # iOS Codable과 1:1 매칭되는 API 응답 스키마
│   │   ├── data/provider.py # Yahoo Finance 공개 API + 유료 API 확장 어댑터
│   │   ├── engine/
│   │   │   ├── features.py  # 27개 무누수(Strictly Causal) 정량 피처
│   │   │   ├── regime.py    # KOSPI/SPY/BTC 시장 국면 탐지 & 적응형 가중치
│   │   │   ├── model.py     # 5d/15d/40d Purged Walk-Forward ML + 팩터 앙상블
│   │   │   ├── pricing.py   # Triple-Barrier 매수가·보유기간·목표매도가·손절가
│   │   │   ├── selector.py  # 상관관계 분산 필터(< 0.80) 적용 Top 3 선정
│   │   │   └── backtest.py  # 수수료/슬리피지 반영 Walk-Forward 백테스터
│   │   └── main.py          # FastAPI REST 서버
│   └── tests/               # 단위·통합·미래누수 차단 검증 테스트
└── ios/                     # SwiftUI 네이티브 iOS 앱 (iOS 17+, Swift 5.9)
    ├── project.yml          # XcodeGen 설정 (Mac에서 명령 1줄로 .xcodeproj 생성)
    ├── Pick3/               # MVVM (@Observable) SwiftUI 소스코드
    └── Pick3Tests/          # Swift XCTest 모델 디코딩 테스트
```

---

## 1. 완전 무료 24시간 자동 배포 (GitHub Actions + GitHub Pages) — 권장

Mac을 꺼두거나 밖에서 LTE/5G로 아이폰 앱을 켜도 24시간 동작하도록 **GitHub Actions**가 매일 정해진 시간에 Python 퀀트/ML 엔진을 자동 실행해 JSON 피드를 배포합니다.

- **자동 갱신 스케줄**:
  - 평일 오후 4:00 (KST) — 국내장 마감 직후
  - 평일 오전 6:30 (KST) — 미국장 마감 직후
  - 주말 오전 9:00 (KST) — 코인 시장 업데이트
- **최초 1회 설정 (GitHub 웹에서 30초)**:
  1. GitHub 무료 계정은 **Public 저장소**에서 GitHub Pages를 무료로 제공합니다. (저장소 `Settings → General → Danger Zone → Change visibility → Public`, GitHub Pro 계정은 Private 유지 가능)
  2. 저장소 `Settings → Pages → Build and deployment → Source`를 **GitHub Actions**로 선택합니다.
  3. 상단 **Actions** 탭 → **Publish Pick3 Daily Quant Recommendations** → **Run workflow**를 한 번 클릭하면 약 1분 뒤 `https://dhs06050203-code.github.io/pick3-ios/api/v1/picks/top3.json` 주소가 열립니다.
  4. iOS 앱은 기본적으로 이 주소에 자동 연결되어 있습니다!

---

## 2. Mac에서 Xcode로 iOS 앱 빌드하기

1. **XcodeGen 설치** (최초 1회):
   ```bash
   brew install xcodegen
   ```
2. **Xcode 프로젝트 생성 및 열기**:
   ```bash
   cd ios
   xcodegen generate
   open Pick3.xcodeproj
   ```
3. Xcode에서 **Simulator** 또는 연결된 **iPhone**을 선택하고 `⌘R`로 빌드/설치합니다.

---

## 3. (선택) 로컬 Mac에서 실시간 백엔드 서버 직접 실행

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 서버 실행
uvicorn app.main:app --host 0.0.0.0 --port 8000

# 테스트 & Walk-Forward 백테스트
.venv/bin/pytest -v
.venv/bin/python -m app.engine.backtest
```

> **면책 고지**: 본 프로젝트는 정량적 데이터 분석 및 머신러닝 기반 투자 의사결정 보조 도구이며, 특정 종목의 매수·매도를 권유하거나 투자 수익을 보장하지 않습니다.

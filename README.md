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

## 1. 백엔드 실행 (Python 퀀트/ML 서버)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 서버 실행
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- 헬스체크: `GET http://127.0.0.1:8000/health`
- 오늘의 Top 3 추천: `GET http://127.0.0.1:8000/api/v1/picks/top3`
- 백테스트 성과 리포트: `GET http://127.0.0.1:8000/api/v1/performance`

### Walk-Forward 백테스트 & 테스트 실행

```bash
cd backend
.venv/bin/pytest -v
.venv/bin/python -m app.engine.backtest
```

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
3. Xcode에서 **Simulator(iPhone 15/16 Pro)** 또는 연결된 실기기를 선택하고 `⌘R`로 빌드/실행합니다.
   - 시뮬레이터는 기본적으로 `http://127.0.0.1:8000`에 자동 연결됩니다.
   - 실기기 iPhone에서 테스트할 때는 앱 우측 상단 설정 버튼(⚙️)에서 Mac의 로컬 IP(예: `http://192.168.0.10:8000`)를 입력하면 바로 연동됩니다.
   - 백엔드가 꺼져 있어도 프리뷰 데모 데이터로 UI를 즉시 체험할 수 있습니다.

---

> **면책 고지**: 본 프로젝트는 정량적 데이터 분석 및 머신러닝 기반 투자 의사결정 보조 도구이며, 특정 종목의 매수·매도를 권유하거나 투자 수익을 보장하지 않습니다.

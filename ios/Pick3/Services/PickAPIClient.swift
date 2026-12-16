import Foundation

enum PickAPIError: LocalizedError {
    case invalidURL
    case httpError(Int)
    case decodingError(String)
    case networkError(String)

    var errorDescription: String? {
        switch self {
        case .invalidURL:
            return "서버 URL 형식이 올바르지 않습니다."
        case .httpError(let code):
            return "서버 응답 오류 (HTTP \(code))"
        case .decodingError(let msg):
            return "응답 데이터 파싱 실패: \(msg)"
        case .networkError(let msg):
            return "서버에 연결할 수 없습니다: \(msg)"
        }
    }
}

final class PickAPIClient {
    // Default: free 24/7 GitHub Pages static JSON updated automatically by GitHub Actions.
    // For local Mac FastAPI server testing, override in app Settings to http://127.0.0.1:8000
    static let defaultBaseURL = "https://dhs06050203-code.github.io/pick3-ios"
    private static let baseURLKey = "pick3_api_base_url"

    var baseURLString: String {
        get {
            UserDefaults.standard.string(forKey: Self.baseURLKey) ?? Self.defaultBaseURL
        }
        set {
            let trimmed = newValue.trimmingCharacters(in: .whitespacesAndNewlines)
            UserDefaults.standard.set(trimmed.isEmpty ? Self.defaultBaseURL : trimmed, forKey: Self.baseURLKey)
        }
    }

    private let session: URLSession
    private let decoder: JSONDecoder

    init(session: URLSession = .shared) {
        self.session = session
        self.decoder = JSONDecoder()
    }

    func fetchTop3(refresh: Bool = false) async throws -> Top3Response {
        let query = refresh ? "?refresh=true&_t=\(Int(Date().timeIntervalSince1970))" : ""
        return try await request(path: "/api/v1/picks/top3.json" + query, bypassCache: refresh, as: Top3Response.self)
    }

    func fetchPerformance(refresh: Bool = false) async throws -> BacktestReport {
        let query = refresh ? "?refresh=true&_t=\(Int(Date().timeIntervalSince1970))" : ""
        return try await request(path: "/api/v1/performance.json" + query, bypassCache: refresh, as: BacktestReport.self)
    }

    private func request<T: Decodable>(path: String, bypassCache: Bool, as type: T.Type) async throws -> T {
        let cleanedBase = baseURLString.hasSuffix("/") ? String(baseURLString.dropLast()) : baseURLString
        guard let url = URL(string: cleanedBase + path) else {
            throw PickAPIError.invalidURL
        }

        var req = URLRequest(url: url)
        req.timeoutInterval = 30
        if bypassCache {
            req.cachePolicy = .reloadIgnoringLocalCacheData
        }

        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await session.data(for: req)
        } catch {
            throw PickAPIError.networkError(error.localizedDescription)
        }

        if let http = response as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
            throw PickAPIError.httpError(http.statusCode)
        }

        do {
            return try decoder.decode(T.self, from: data)
        } catch {
            throw PickAPIError.decodingError(error.localizedDescription)
        }
    }
}

enum PreviewFixtures {
    private static let krRegime = MarketRegimeInfo(
        assetClass: .krStock,
        regime: .sideways,
        labelKR: "박스권 횡보장",
        benchmarkSymbol: "^KS11",
        trendScore: 0.08,
        volatilityPercentile: 48.0
    )
    private static let usRegime = MarketRegimeInfo(
        assetClass: .usStock,
        regime: .bullTrend,
        labelKR: "상승 추세장",
        benchmarkSymbol: "SPY",
        trendScore: 0.42,
        volatilityPercentile: 34.0
    )
    private static let cryptoRegime = MarketRegimeInfo(
        assetClass: .crypto,
        regime: .highVolBear,
        labelKR: "고변동성 하락장",
        benchmarkSymbol: "BTC-USD",
        trendScore: -0.28,
        volatilityPercentile: 74.0
    )

    private static let krPicks: [PickRecommendation] = [
        PickRecommendation(
            rank: 1,
            ticker: "012450.KS",
            displaySymbol: "012450",
            name: "한화에어로스페이스",
            assetClass: .krStock,
            currency: "KRW",
            sector: "방산",
            currentPrice: 382000,
            buyPrice: 377000,
            buyZoneLow: 373000,
            buyZoneHigh: 379500,
            buyDiscountPct: -1.31,
            holdingDaysMin: 25,
            holdingDaysMax: 45,
            holdingPeriodLabel: "25~45일",
            targetSellPrice: 432000,
            expectedReturnPct: 14.59,
            stopLossPrice: 354500,
            stopLossPct: -5.97,
            riskRewardRatio: 2.44,
            targetSellDate: "2027-02-02",
            trailingStopPct: 4.8,
            sellTimingSummary: "목표가 도달 또는 02/02 청산 · 손익비 2.4:1",
            exitStrategyDetail: "1) 목표 매도가 도달 시 전량 또는 50% 분할 익절\n2) 목표가 미도달 시 2027-02-02(25~45일) 종가 기준 시간 청산\n3) 수익 구간(+7.3% 이상) 진입 후 고점 대비 -4.8% 이탈 시 트레일링 익절\n4) 종가 기준 손절가(-6.0%) 하향 이탈 시 기계적 손절",
            convictionScore: 84.1,
            winProbabilityPct: 68.5,
            expectedSharpe: 2.08,
            regime: .sideways,
            rationalePoints: [
                "다중 시계열 ML 모델이 25~45일 보유 구간에서 기대 샤프지수 2.08 · 보정 승률 69%로 최상위 우위를 포착했습니다.",
                "[와이코프] 매집 Phase C · 스프링(Spring) — 지지선 하향 이탈 후 빠른 회복(Spring)이 확인되어 최적 매집 타점입니다.",
                "현재가 대비 -1.3% 지정가 눌림목 매수 시 기대수익 +14.6% / 손절 -6.0%로 손익비 2.4:1을 확보합니다."
            ],
            factorBreakdown: FactorBreakdown(momentum: 82, entryTiming: 83, moneyFlow: 88, volatilityQuality: 76, relativeStrength: 85, mlPrediction: 86),
            timingSignals: TimingSignals(
                wyckoffPhase: "ACCUMULATION_C",
                wyckoffEvent: "SPRING",
                wyckoffLabelKR: "매집 Phase C · 스프링(Spring)",
                wyckoffBias: "BULLISH",
                harmonicPattern: "NONE",
                harmonicDirection: "NEUTRAL",
                harmonicLabelKR: "하모닉 패턴 없음",
                harmonicMatchQuality: 0,
                harmonicPrzLow: nil,
                harmonicPrzHigh: nil,
                timingScore: 0.95,
                summaryKR: "와이코프: 매집 Phase C · 스프링(Spring)"
            )
        ),
        PickRecommendation(
            rank: 2,
            ticker: "000660.KS",
            displaySymbol: "000660",
            name: "SK하이닉스",
            assetClass: .krStock,
            currency: "KRW",
            sector: "반도체",
            currentPrice: 196500,
            buyPrice: 193500,
            buyZoneLow: 191000,
            buyZoneHigh: 195000,
            buyDiscountPct: -1.53,
            holdingDaysMin: 10,
            holdingDaysMax: 18,
            holdingPeriodLabel: "10~18일",
            targetSellPrice: 218000,
            expectedReturnPct: 12.66,
            stopLossPrice: 183500,
            stopLossPct: -5.17,
            riskRewardRatio: 2.45,
            targetSellDate: "2027-01-05",
            trailingStopPct: 4.5,
            sellTimingSummary: "목표가 도달 또는 01/05 청산 · 손익비 2.5:1",
            exitStrategyDetail: "1) 목표 매도가 도달 시 전량 또는 50% 분할 익절\n2) 목표가 미도달 시 2027-01-05(10~18일) 종가 기준 시간 청산\n3) 수익 구간(+6.3% 이상) 진입 후 고점 대비 -4.5% 이탈 시 트레일링 익절\n4) 종가 기준 손절가(-5.2%) 하향 이탈 시 기계적 손절",
            convictionScore: 79.8,
            winProbabilityPct: 65.4,
            expectedSharpe: 1.82,
            regime: .sideways,
            rationalePoints: [
                "다중 시계열 ML 모델이 10~18일 보유 구간에서 기대 샤프지수 1.82 · 보정 승률 65%로 우위를 포착했습니다.",
                "박스권 횡보장 환경에서 '위험조정 모멘텀(84점)'과 '시장 대비 상대강도(81점)' 지표가 동반 강세를 보입니다.",
                "현재가 대비 -1.5% 지정가 눌림목 매수 시 기대수익 +12.7% / 손절 -5.2%로 손익비 2.5:1을 확보합니다."
            ],
            factorBreakdown: FactorBreakdown(momentum: 84, entryTiming: 77, moneyFlow: 79, volatilityQuality: 71, relativeStrength: 81, mlPrediction: 82)
        ),
        PickRecommendation(
            rank: 3,
            ticker: "105560.KS",
            displaySymbol: "105560",
            name: "KB금융",
            assetClass: .krStock,
            currency: "KRW",
            sector: "금융",
            currentPrice: 92400,
            buyPrice: 91200,
            buyZoneLow: 90100,
            buyZoneHigh: 91900,
            buyDiscountPct: -1.30,
            holdingDaysMin: 10,
            holdingDaysMax: 18,
            holdingPeriodLabel: "10~18일",
            targetSellPrice: 101500,
            expectedReturnPct: 11.29,
            stopLossPrice: 86800,
            stopLossPct: -4.82,
            riskRewardRatio: 2.34,
            targetSellDate: "2027-01-05",
            trailingStopPct: 3.8,
            sellTimingSummary: "목표가 도달 또는 01/05 청산 · 손익비 2.3:1",
            exitStrategyDetail: "1) 목표 매도가 도달 시 전량 또는 50% 분할 익절\n2) 목표가 미도달 시 2027-01-05(10~18일) 종가 기준 시간 청산\n3) 수익 구간(+5.6% 이상) 진입 후 고점 대비 -3.8% 이탈 시 트레일링 익절\n4) 종가 기준 손절가(-4.8%) 하향 이탈 시 기계적 손절",
            convictionScore: 76.5,
            winProbabilityPct: 63.1,
            expectedSharpe: 1.64,
            regime: .sideways,
            rationalePoints: [
                "다중 시계열 ML 모델이 10~18일 보유 구간에서 기대 샤프지수 1.64 · 보정 승률 63%로 우위를 포착했습니다.",
                "박스권 횡보장 환경에서 '변동성 안정성(85점)'과 '눌림목 진입 타이밍(80점)' 지표가 동반 강세를 보입니다.",
                "현재가 대비 -1.3% 지정가 눌림목 매수 시 기대수익 +11.3% / 손절 -4.8%로 손익비 2.3:1을 확보합니다."
            ],
            factorBreakdown: FactorBreakdown(momentum: 74, entryTiming: 80, moneyFlow: 76, volatilityQuality: 85, relativeStrength: 78, mlPrediction: 77)
        ),
    ]

    private static let usPicks: [PickRecommendation] = [
        PickRecommendation(
            rank: 1,
            ticker: "NVDA",
            displaySymbol: "NVDA",
            name: "NVIDIA",
            assetClass: .usStock,
            currency: "USD",
            sector: "Semiconductors",
            currentPrice: 142.80,
            buyPrice: 140.50,
            buyZoneLow: 138.90,
            buyZoneHigh: 141.60,
            buyDiscountPct: -1.61,
            holdingDaysMin: 10,
            holdingDaysMax: 18,
            holdingPeriodLabel: "10~18일",
            targetSellPrice: 158.90,
            expectedReturnPct: 13.10,
            stopLossPrice: 133.20,
            stopLossPct: -5.20,
            riskRewardRatio: 2.52,
            targetSellDate: "2026-12-29",
            trailingStopPct: 4.2,
            sellTimingSummary: "목표가 도달 또는 12/29 청산 · 손익비 2.5:1",
            exitStrategyDetail: "1) 목표 매도가 도달 시 전량 또는 50% 분할 익절\n2) 목표가 미도달 시 2026-12-29(10~18일) 종가 기준 시간 청산\n3) 수익 구간(+6.5% 이상) 진입 후 고점 대비 -4.2% 이탈 시 트레일링 익절\n4) 종가 기준 손절가(-5.2%) 하향 이탈 시 기계적 손절",
            convictionScore: 88.4,
            winProbabilityPct: 71.2,
            expectedSharpe: 2.34,
            regime: .bullTrend,
            rationalePoints: [
                "다중 시계열 ML 모델이 10~18일 보유 구간에서 기대 샤프지수 2.34 · 보정 승률 71%로 최상위 우위를 포착했습니다.",
                "[타이밍] 매집 Phase D · 최종지지(LPS) · 상승 반전 가틀리(Gartley)(84%) PRZ 구간에 근접해 눌림목 타점으로 유효합니다.",
                "현재가 대비 -1.6% 지정가 눌림목 매수 시 기대수익 +13.1% / 손절 -5.2%로 손익비 2.5:1을 확보합니다."
            ],
            factorBreakdown: FactorBreakdown(momentum: 91, entryTiming: 78, moneyFlow: 84, volatilityQuality: 72, relativeStrength: 87, mlPrediction: 92),
            timingSignals: TimingSignals(
                wyckoffPhase: "ACCUMULATION_D",
                wyckoffEvent: "LPS",
                wyckoffLabelKR: "매집 Phase D · 최종지지(LPS)",
                wyckoffBias: "BULLISH",
                harmonicPattern: "GARTLEY",
                harmonicDirection: "BULLISH",
                harmonicLabelKR: "상승 반전 가틀리(Gartley)",
                harmonicMatchQuality: 84.0,
                harmonicPrzLow: 138.20,
                harmonicPrzHigh: 141.80,
                timingScore: 0.86,
                summaryKR: "와이코프: 매집 Phase D · 최종지지(LPS) · 하모닉: 상승 반전 가틀리(84%)"
            )
        ),
        PickRecommendation(
            rank: 2,
            ticker: "AVGO",
            displaySymbol: "AVGO",
            name: "Broadcom",
            assetClass: .usStock,
            currency: "USD",
            sector: "Semiconductors",
            currentPrice: 182.40,
            buyPrice: 179.80,
            buyZoneLow: 177.50,
            buyZoneHigh: 181.20,
            buyDiscountPct: -1.43,
            holdingDaysMin: 10,
            holdingDaysMax: 18,
            holdingPeriodLabel: "10~18일",
            targetSellPrice: 201.50,
            expectedReturnPct: 12.07,
            stopLossPrice: 170.80,
            stopLossPct: -5.01,
            riskRewardRatio: 2.41,
            targetSellDate: "2026-12-29",
            trailingStopPct: 4.0,
            sellTimingSummary: "목표가 도달 또는 12/29 청산 · 손익비 2.4:1",
            exitStrategyDetail: "1) 목표 매도가 도달 시 전량 또는 50% 분할 익절\n2) 목표가 미도달 시 2026-12-29(10~18일) 종가 기준 시간 청산\n3) 수익 구간(+6.0% 이상) 진입 후 고점 대비 -4.0% 이탈 시 트레일링 익절\n4) 종가 기준 손절가(-5.0%) 하향 이탈 시 기계적 손절",
            convictionScore: 83.2,
            winProbabilityPct: 67.8,
            expectedSharpe: 2.02,
            regime: .bullTrend,
            rationalePoints: [
                "다중 시계열 ML 모델이 10~18일 보유 구간에서 기대 샤프지수 2.02 · 보정 승률 68%로 우위를 포착했습니다.",
                "상승 추세장 환경에서 '거래량·자금 유입(86점)'과 '위험조정 모멘텀(85점)' 지표가 동반 강세를 보입니다.",
                "현재가 대비 -1.4% 지정가 눌림목 매수 시 기대수익 +12.1% / 손절 -5.0%로 손익비 2.4:1을 확보합니다."
            ],
            factorBreakdown: FactorBreakdown(momentum: 85, entryTiming: 79, moneyFlow: 86, volatilityQuality: 74, relativeStrength: 82, mlPrediction: 84)
        ),
        PickRecommendation(
            rank: 3,
            ticker: "MSFT",
            displaySymbol: "MSFT",
            name: "Microsoft",
            assetClass: .usStock,
            currency: "USD",
            sector: "Software",
            currentPrice: 446.20,
            buyPrice: 441.50,
            buyZoneLow: 437.80,
            buyZoneHigh: 444.00,
            buyDiscountPct: -1.05,
            holdingDaysMin: 25,
            holdingDaysMax: 45,
            holdingPeriodLabel: "25~45일",
            targetSellPrice: 486.00,
            expectedReturnPct: 10.08,
            stopLossPrice: 423.00,
            stopLossPct: -4.19,
            riskRewardRatio: 2.41,
            targetSellDate: "2027-02-02",
            trailingStopPct: 3.4,
            sellTimingSummary: "목표가 도달 또는 02/02 청산 · 손익비 2.4:1",
            exitStrategyDetail: "1) 목표 매도가 도달 시 전량 또는 50% 분할 익절\n2) 목표가 미도달 시 2027-02-02(25~45일) 종가 기준 시간 청산\n3) 수익 구간(+5.0% 이상) 진입 후 고점 대비 -3.4% 이탈 시 트레일링 익절\n4) 종가 기준 손절가(-4.2%) 하향 이탈 시 기계적 손절",
            convictionScore: 78.9,
            winProbabilityPct: 64.9,
            expectedSharpe: 1.79,
            regime: .bullTrend,
            rationalePoints: [
                "다중 시계열 ML 모델이 25~45일 보유 구간에서 기대 샤프지수 1.79 · 보정 승률 65%로 우위를 포착했습니다.",
                "상승 추세장 환경에서 '변동성 안정성(88점)'과 '눌림목 진입 타이밍(81점)' 지표가 동반 강세를 보입니다.",
                "현재가 대비 -1.1% 지정가 눌림목 매수 시 기대수익 +10.1% / 손절 -4.2%로 손익비 2.4:1을 확보합니다."
            ],
            factorBreakdown: FactorBreakdown(momentum: 77, entryTiming: 81, moneyFlow: 75, volatilityQuality: 88, relativeStrength: 76, mlPrediction: 79)
        ),
    ]

    private static let cryptoPicks: [PickRecommendation] = [
        PickRecommendation(
            rank: 1,
            ticker: "SOL-USD",
            displaySymbol: "SOL",
            name: "솔라나",
            assetClass: .crypto,
            currency: "USD",
            sector: "Layer 1",
            currentPrice: 228.40,
            buyPrice: 223.10,
            buyZoneLow: 219.50,
            buyZoneHigh: 225.40,
            buyDiscountPct: -2.32,
            holdingDaysMin: 4,
            holdingDaysMax: 8,
            holdingPeriodLabel: "4~8일",
            targetSellPrice: 256.80,
            expectedReturnPct: 15.11,
            stopLossPrice: 209.40,
            stopLossPct: -6.14,
            riskRewardRatio: 2.46,
            targetSellDate: "2026-12-23",
            trailingStopPct: 5.5,
            sellTimingSummary: "목표가 도달 또는 12/23 청산 · 손익비 2.5:1",
            exitStrategyDetail: "1) 목표 매도가 도달 시 전량 또는 50% 분할 익절\n2) 목표가 미도달 시 2026-12-23(4~8일) 종가 기준 시간 청산\n3) 수익 구간(+7.6% 이상) 진입 후 고점 대비 -5.5% 이탈 시 트레일링 익절\n4) 종가 기준 손절가(-6.1%) 하향 이탈 시 기계적 손절",
            convictionScore: 81.6,
            winProbabilityPct: 66.0,
            expectedSharpe: 1.95,
            regime: .highVolBear,
            rationalePoints: [
                "다중 시계열 ML 모델이 4~8일 보유 구간에서 기대 샤프지수 1.95 · 보정 승률 66%로 최상위 우위를 포착했습니다.",
                "고변동성 하락장 환경에서 '위험조정 모멘텀(86점)'과 '거래량·자금 유입(81점)' 지표가 동반 강세를 보입니다.",
                "현재가 대비 -2.3% 지정가 눌림목 매수 시 기대수익 +15.1% / 손절 -6.1%로 손익비 2.5:1을 확보합니다."
            ],
            factorBreakdown: FactorBreakdown(momentum: 86, entryTiming: 75, moneyFlow: 81, volatilityQuality: 68, relativeStrength: 80, mlPrediction: 83)
        ),
        PickRecommendation(
            rank: 2,
            action: .holdCash,
            allocationPct: 66.7,
            ticker: "CASH-CRYPTO",
            displaySymbol: "CASH",
            name: "현금 보유 (67% 비중)",
            assetClass: .crypto,
            currency: "USD",
            sector: "현금성 자산 · 관망",
            currentPrice: 1.0,
            buyPrice: 1.0,
            buyZoneLow: 1.0,
            buyZoneHigh: 1.0,
            buyDiscountPct: 0.0,
            holdingDaysMin: 5,
            holdingDaysMax: 15,
            holdingPeriodLabel: "추세 회복 시까지",
            targetSellPrice: 1.0,
            expectedReturnPct: 0.0,
            stopLossPrice: 1.0,
            stopLossPct: 0.0,
            riskRewardRatio: 0.0,
            targetSellDate: "2026-12-22",
            trailingStopPct: 0.0,
            sellTimingSummary: "코인 잔여 67% 현금 대기 · 추세·변동성 안정 시 분할 진입",
            exitStrategyDetail: "1) 현재 코인(고변동성 하락장)은 무리한 신규 매수보다 원금 방어가 유리한 구간입니다.\n2) 해당 자산군 투자금의 67%는 현금(또는 달러·MMF)으로 보유하며 변동성 진정을 대기하세요.\n3) 벤치마크(BTC-USD) 추세 회복 및 기대 손익비 1.8:1 이상 종목 출현 시 자동 재진입 신호가 발생합니다.",
            convictionScore: 86.0,
            winProbabilityPct: 100.0,
            expectedSharpe: 0.0,
            regime: .highVolBear,
            rationalePoints: [
                "코인 벤치마크(BTC-USD)가 '고변동성 하락장' 국면(추세 점수 -0.28, 변동성 백분위 74%)에 있어 방어적 현금 비중(67%) 확보가 유리합니다.",
                "코인 유니버스 중 기대수익률·기대 샤프지수·손익비(1.8:1 이상) 기준을 모두 통과한 종목이 1개에 그쳐, 억지 매수 대신 현금 보유를 선택했습니다.",
                "하락·변동성 장세에서 현금을 보유하면 최대낙폭(MDD)을 줄이고 추세 전환 시 더 유리한 가격대에서 재진입 여력을 확보할 수 있습니다."
            ],
            factorBreakdown: FactorBreakdown(momentum: 40, entryTiming: 25, moneyFlow: 35, volatilityQuality: 95, relativeStrength: 50, mlPrediction: 30)
        ),
    ]

    static let sampleTop3 = Top3Response(
        generatedAt: "2026-12-15T12:00:00Z",
        asOfDate: "2026-12-15",
        dataSource: "Demo Preview Data",
        marketRegimes: [krRegime, usRegime, cryptoRegime],
        picks: [usPicks[0], krPicks[0], cryptoPicks[0]],
        assetClassPicks: [
            AssetClassPicks(
                assetClass: .krStock,
                regime: krRegime,
                buyCount: 3,
                cashAllocationPct: 0.0,
                stanceLabelKR: "적극 매수 (3종목)",
                stanceSummary: "유망 종목 3개가 매수 타이밍과 손익비 기준을 모두 충족했습니다.",
                picks: krPicks
            ),
            AssetClassPicks(
                assetClass: .usStock,
                regime: usRegime,
                buyCount: 3,
                cashAllocationPct: 0.0,
                stanceLabelKR: "적극 매수 (3종목)",
                stanceSummary: "유망 종목 3개가 매수 타이밍과 손익비 기준을 모두 충족했습니다.",
                picks: usPicks
            ),
            AssetClassPicks(
                assetClass: .crypto,
                regime: cryptoRegime,
                buyCount: 1,
                cashAllocationPct: 66.7,
                stanceLabelKR: "방어적 선별 · 현금 67%",
                stanceSummary: "매수 적기 종목이 1개뿐이어서 67% 현금 보유로 리스크를 방어합니다.",
                picks: cryptoPicks
            ),
        ],
        disclaimer: "본 추천은 과거 시장 데이터와 정량적 ML/팩터 모델을 기반으로 산출된 참고 정보이며, 투자 수익을 보장하지 않습니다. 모든 투자 판단과 책임은 투자자 본인에게 있습니다."
    )

    static let sampleBacktest = BacktestReport(
        generatedAt: "2026-12-08T12:00:00Z",
        periodStart: "2026-04-01",
        periodEnd: "2026-11-20",
        dataSource: "Demo Preview Data",
        totalTrades: 24,
        winRatePct: 62.5,
        avgReturnPerTradePct: 3.42,
        cumulativeReturnPct: 28.6,
        annualizedSharpe: 1.84,
        maxDrawdownPct: -6.4,
        avgHoldingDays: 11.8,
        profitFactor: 2.15,
        exitBreakdown: ["TAKE_PROFIT": 11, "STOP_LOSS": 6, "TIME_EXIT": 7],
        byAssetClass: [
            AssetClassPerformance(assetClass: .krStock, trades: 7, winRatePct: 57.1, avgReturnPct: 2.45),
            AssetClassPerformance(assetClass: .usStock, trades: 10, winRatePct: 70.0, avgReturnPct: 3.90),
            AssetClassPerformance(assetClass: .crypto, trades: 7, winRatePct: 57.1, avgReturnPct: 3.71),
        ]
    )
}

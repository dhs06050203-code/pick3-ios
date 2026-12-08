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
    static let sampleTop3 = Top3Response(
        generatedAt: "2026-12-08T12:00:00Z",
        asOfDate: "2026-12-08",
        dataSource: "Demo Preview Data",
        marketRegimes: [
            MarketRegimeInfo(assetClass: .krStock, regime: .sideways, labelKR: "박스권 횡보장", benchmarkSymbol: "^KS11", trendScore: 0.08, volatilityPercentile: 48.0),
            MarketRegimeInfo(assetClass: .usStock, regime: .bullTrend, labelKR: "상승 추세장", benchmarkSymbol: "SPY", trendScore: 0.42, volatilityPercentile: 34.0),
            MarketRegimeInfo(assetClass: .crypto, regime: .bullTrend, labelKR: "상승 추세장", benchmarkSymbol: "BTC-USD", trendScore: 0.51, volatilityPercentile: 58.0),
        ],
        picks: [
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
                    "상승 추세장 환경에서 '위험조정 모멘텀(91점)'과 '시장 대비 상대강도(87점)' 지표가 동반 강세를 보입니다.",
                    "현재가 대비 -1.6% 지정가 눌림목 매수 시 기대수익 +13.1% / 손절 -5.2%로 손익비 2.5:1을 확보합니다."
                ],
                factorBreakdown: FactorBreakdown(momentum: 91, entryTiming: 78, moneyFlow: 84, volatilityQuality: 72, relativeStrength: 87, mlPrediction: 92)
            ),
            PickRecommendation(
                rank: 2,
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
                    "박스권 횡보장 환경에서 '거래량·자금 유입(88점)'과 '눌림목 진입 타이밍(83점)' 지표가 동반 강세를 보입니다.",
                    "현재가 대비 -1.3% 지정가 눌림목 매수 시 기대수익 +14.6% / 손절 -6.0%로 손익비 2.4:1을 확보합니다."
                ],
                factorBreakdown: FactorBreakdown(momentum: 82, entryTiming: 83, moneyFlow: 88, volatilityQuality: 76, relativeStrength: 85, mlPrediction: 86)
            ),
            PickRecommendation(
                rank: 3,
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
                targetSellDate: "2026-12-13",
                trailingStopPct: 5.5,
                sellTimingSummary: "목표가 도달 또는 12/13 청산 · 손익비 2.5:1",
                exitStrategyDetail: "1) 목표 매도가 도달 시 전량 또는 50% 분할 익절\n2) 목표가 미도달 시 2026-12-13(4~8일) 종가 기준 시간 청산\n3) 수익 구간(+7.6% 이상) 진입 후 고점 대비 -5.5% 이탈 시 트레일링 익절\n4) 종가 기준 손절가(-6.1%) 하향 이탈 시 기계적 손절",
                convictionScore: 81.6,
                winProbabilityPct: 66.0,
                expectedSharpe: 1.95,
                regime: .bullTrend,
                rationalePoints: [
                    "다중 시계열 ML 모델이 4~8일 보유 구간에서 기대 샤프지수 1.95 · 보정 승률 66%로 최상위 우위를 포착했습니다.",
                    "상승 추세장 환경에서 '위험조정 모멘텀(86점)'과 '거래량·자금 유입(81점)' 지표가 동반 강세를 보입니다.",
                    "현재가 대비 -2.3% 지정가 눌림목 매수 시 기대수익 +15.1% / 손절 -6.1%로 손익비 2.5:1을 확보합니다."
                ],
                factorBreakdown: FactorBreakdown(momentum: 86, entryTiming: 75, moneyFlow: 81, volatilityQuality: 68, relativeStrength: 80, mlPrediction: 83)
            )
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

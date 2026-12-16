import Foundation
import SwiftUI

enum AssetClass: String, Codable, CaseIterable, Identifiable {
    case krStock = "KR_STOCK"
    case usStock = "US_STOCK"
    case crypto = "CRYPTO"

    var id: String { rawValue }

    var labelKR: String {
        switch self {
        case .krStock: return "국내주식"
        case .usStock: return "미국주식"
        case .crypto: return "코인"
        }
    }

    var badgeColor: Color {
        switch self {
        case .krStock: return Color(red: 0.16, green: 0.48, blue: 0.96)
        case .usStock: return Color(red: 0.13, green: 0.68, blue: 0.51)
        case .crypto: return Color(red: 0.95, green: 0.56, blue: 0.14)
        }
    }
}

enum PickAction: String, Codable {
    case buy = "BUY"
    case holdCash = "HOLD_CASH"

    var labelKR: String {
        switch self {
        case .buy: return "매수 추천"
        case .holdCash: return "현금 보유"
        }
    }
}

enum MarketRegime: String, Codable {
    case bullTrend = "BULL_TREND"
    case sideways = "SIDEWAYS"
    case highVolBear = "HIGH_VOL_BEAR"

    var iconName: String {
        switch self {
        case .bullTrend: return "arrow.up.right.circle.fill"
        case .sideways: return "arrow.left.and.right.circle.fill"
        case .highVolBear: return "exclamationmark.triangle.fill"
        }
    }

    var tintColor: Color {
        switch self {
        case .bullTrend: return .green
        case .sideways: return .orange
        case .highVolBear: return .red
        }
    }
}

struct MarketRegimeInfo: Codable, Identifiable {
    var id: String { assetClass.rawValue }
    let assetClass: AssetClass
    let regime: MarketRegime
    let labelKR: String
    let benchmarkSymbol: String
    let trendScore: Double
    let volatilityPercentile: Double

    enum CodingKeys: String, CodingKey {
        case assetClass = "asset_class"
        case regime
        case labelKR = "label_kr"
        case benchmarkSymbol = "benchmark_symbol"
        case trendScore = "trend_score"
        case volatilityPercentile = "volatility_percentile"
    }
}

struct FactorBreakdown: Codable {
    let momentum: Double
    let entryTiming: Double
    let moneyFlow: Double
    let volatilityQuality: Double
    let relativeStrength: Double
    let mlPrediction: Double

    enum CodingKeys: String, CodingKey {
        case momentum
        case entryTiming = "entry_timing"
        case moneyFlow = "money_flow"
        case volatilityQuality = "volatility_quality"
        case relativeStrength = "relative_strength"
        case mlPrediction = "ml_prediction"
    }
}

struct TimingSignals: Codable {
    let wyckoffPhase: String
    let wyckoffEvent: String
    let wyckoffLabelKR: String
    let wyckoffBias: String
    let harmonicPattern: String
    let harmonicDirection: String
    let harmonicLabelKR: String
    let harmonicMatchQuality: Double
    let harmonicPrzLow: Double?
    let harmonicPrzHigh: Double?
    let timingScore: Double
    let summaryKR: String

    var hasHarmonic: Bool { harmonicPattern != "NONE" }

    var wyckoffColor: Color {
        switch wyckoffBias {
        case "BULLISH": return .green
        case "BEARISH": return .red
        default: return .secondary
        }
    }

    var harmonicColor: Color {
        switch harmonicDirection {
        case "BULLISH": return .purple
        case "BEARISH": return .red
        default: return .secondary
        }
    }

    enum CodingKeys: String, CodingKey {
        case wyckoffPhase = "wyckoff_phase"
        case wyckoffEvent = "wyckoff_event"
        case wyckoffLabelKR = "wyckoff_label_kr"
        case wyckoffBias = "wyckoff_bias"
        case harmonicPattern = "harmonic_pattern"
        case harmonicDirection = "harmonic_direction"
        case harmonicLabelKR = "harmonic_label_kr"
        case harmonicMatchQuality = "harmonic_match_quality"
        case harmonicPrzLow = "harmonic_prz_low"
        case harmonicPrzHigh = "harmonic_prz_high"
        case timingScore = "timing_score"
        case summaryKR = "summary_kr"
    }
}

struct PickRecommendation: Codable, Identifiable {
    var id: String { "\(assetClass.rawValue)-\(rank)-\(ticker)" }
    let rank: Int
    let action: PickAction
    let allocationPct: Double
    let ticker: String
    let displaySymbol: String
    let name: String
    let assetClass: AssetClass
    let currency: String
    let sector: String

    let currentPrice: Double
    let buyPrice: Double
    let buyZoneLow: Double
    let buyZoneHigh: Double
    let buyDiscountPct: Double

    let holdingDaysMin: Int
    let holdingDaysMax: Int
    let holdingPeriodLabel: String

    let targetSellPrice: Double
    let expectedReturnPct: Double
    let stopLossPrice: Double
    let stopLossPct: Double
    let riskRewardRatio: Double
    let targetSellDate: String
    let trailingStopPct: Double
    let sellTimingSummary: String
    let exitStrategyDetail: String

    let convictionScore: Double
    let winProbabilityPct: Double
    let expectedSharpe: Double
    let regime: MarketRegime
    let rationalePoints: [String]
    let factorBreakdown: FactorBreakdown
    let timingSignals: TimingSignals?

    var isCashHold: Bool { action == .holdCash }

    enum CodingKeys: String, CodingKey {
        case rank
        case action
        case allocationPct = "allocation_pct"
        case ticker
        case displaySymbol = "display_symbol"
        case name
        case assetClass = "asset_class"
        case currency
        case sector
        case currentPrice = "current_price"
        case buyPrice = "buy_price"
        case buyZoneLow = "buy_zone_low"
        case buyZoneHigh = "buy_zone_high"
        case buyDiscountPct = "buy_discount_pct"
        case holdingDaysMin = "holding_days_min"
        case holdingDaysMax = "holding_days_max"
        case holdingPeriodLabel = "holding_period_label"
        case targetSellPrice = "target_sell_price"
        case expectedReturnPct = "expected_return_pct"
        case stopLossPrice = "stop_loss_price"
        case stopLossPct = "stop_loss_pct"
        case riskRewardRatio = "risk_reward_ratio"
        case targetSellDate = "target_sell_date"
        case trailingStopPct = "trailing_stop_pct"
        case sellTimingSummary = "sell_timing_summary"
        case exitStrategyDetail = "exit_strategy_detail"
        case convictionScore = "conviction_score"
        case winProbabilityPct = "win_probability_pct"
        case expectedSharpe = "expected_sharpe"
        case regime
        case rationalePoints = "rationale_points"
        case factorBreakdown = "factor_breakdown"
        case timingSignals = "timing_signals"
    }

    init(
        rank: Int,
        action: PickAction = .buy,
        allocationPct: Double = 33.3,
        ticker: String,
        displaySymbol: String,
        name: String,
        assetClass: AssetClass,
        currency: String,
        sector: String,
        currentPrice: Double,
        buyPrice: Double,
        buyZoneLow: Double,
        buyZoneHigh: Double,
        buyDiscountPct: Double,
        holdingDaysMin: Int,
        holdingDaysMax: Int,
        holdingPeriodLabel: String,
        targetSellPrice: Double,
        expectedReturnPct: Double,
        stopLossPrice: Double,
        stopLossPct: Double,
        riskRewardRatio: Double,
        targetSellDate: String,
        trailingStopPct: Double,
        sellTimingSummary: String,
        exitStrategyDetail: String,
        convictionScore: Double,
        winProbabilityPct: Double,
        expectedSharpe: Double,
        regime: MarketRegime,
        rationalePoints: [String],
        factorBreakdown: FactorBreakdown,
        timingSignals: TimingSignals? = nil
    ) {
        self.rank = rank
        self.action = action
        self.allocationPct = allocationPct
        self.ticker = ticker
        self.displaySymbol = displaySymbol
        self.name = name
        self.assetClass = assetClass
        self.currency = currency
        self.sector = sector
        self.currentPrice = currentPrice
        self.buyPrice = buyPrice
        self.buyZoneLow = buyZoneLow
        self.buyZoneHigh = buyZoneHigh
        self.buyDiscountPct = buyDiscountPct
        self.holdingDaysMin = holdingDaysMin
        self.holdingDaysMax = holdingDaysMax
        self.holdingPeriodLabel = holdingPeriodLabel
        self.targetSellPrice = targetSellPrice
        self.expectedReturnPct = expectedReturnPct
        self.stopLossPrice = stopLossPrice
        self.stopLossPct = stopLossPct
        self.riskRewardRatio = riskRewardRatio
        self.targetSellDate = targetSellDate
        self.trailingStopPct = trailingStopPct
        self.sellTimingSummary = sellTimingSummary
        self.exitStrategyDetail = exitStrategyDetail
        self.convictionScore = convictionScore
        self.winProbabilityPct = winProbabilityPct
        self.expectedSharpe = expectedSharpe
        self.regime = regime
        self.rationalePoints = rationalePoints
        self.factorBreakdown = factorBreakdown
        self.timingSignals = timingSignals
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        rank = try c.decode(Int.self, forKey: .rank)
        action = try c.decodeIfPresent(PickAction.self, forKey: .action) ?? .buy
        allocationPct = try c.decodeIfPresent(Double.self, forKey: .allocationPct) ?? 33.3
        ticker = try c.decode(String.self, forKey: .ticker)
        displaySymbol = try c.decode(String.self, forKey: .displaySymbol)
        name = try c.decode(String.self, forKey: .name)
        assetClass = try c.decode(AssetClass.self, forKey: .assetClass)
        currency = try c.decode(String.self, forKey: .currency)
        sector = try c.decode(String.self, forKey: .sector)
        currentPrice = try c.decode(Double.self, forKey: .currentPrice)
        buyPrice = try c.decode(Double.self, forKey: .buyPrice)
        buyZoneLow = try c.decode(Double.self, forKey: .buyZoneLow)
        buyZoneHigh = try c.decode(Double.self, forKey: .buyZoneHigh)
        buyDiscountPct = try c.decode(Double.self, forKey: .buyDiscountPct)
        holdingDaysMin = try c.decode(Int.self, forKey: .holdingDaysMin)
        holdingDaysMax = try c.decode(Int.self, forKey: .holdingDaysMax)
        holdingPeriodLabel = try c.decode(String.self, forKey: .holdingPeriodLabel)
        targetSellPrice = try c.decode(Double.self, forKey: .targetSellPrice)
        expectedReturnPct = try c.decode(Double.self, forKey: .expectedReturnPct)
        stopLossPrice = try c.decode(Double.self, forKey: .stopLossPrice)
        stopLossPct = try c.decode(Double.self, forKey: .stopLossPct)
        riskRewardRatio = try c.decode(Double.self, forKey: .riskRewardRatio)
        targetSellDate = try c.decode(String.self, forKey: .targetSellDate)
        trailingStopPct = try c.decode(Double.self, forKey: .trailingStopPct)
        sellTimingSummary = try c.decode(String.self, forKey: .sellTimingSummary)
        exitStrategyDetail = try c.decode(String.self, forKey: .exitStrategyDetail)
        convictionScore = try c.decode(Double.self, forKey: .convictionScore)
        winProbabilityPct = try c.decode(Double.self, forKey: .winProbabilityPct)
        expectedSharpe = try c.decode(Double.self, forKey: .expectedSharpe)
        regime = try c.decode(MarketRegime.self, forKey: .regime)
        rationalePoints = try c.decode([String].self, forKey: .rationalePoints)
        factorBreakdown = try c.decode(FactorBreakdown.self, forKey: .factorBreakdown)
        timingSignals = try c.decodeIfPresent(TimingSignals.self, forKey: .timingSignals)
    }

    func formattedPrice(_ value: Double) -> String {
        PriceFormatter.format(value, currency: currency)
    }

    var shortSellDate: String {
        let parts = targetSellDate.split(separator: "-")
        guard parts.count == 3 else { return targetSellDate }
        return "\(parts[1])/\(parts[2])"
    }
}

struct AssetClassPicks: Codable, Identifiable {
    var id: String { assetClass.rawValue }
    let assetClass: AssetClass
    let regime: MarketRegimeInfo
    let buyCount: Int
    let cashAllocationPct: Double
    let stanceLabelKR: String
    let stanceSummary: String
    let picks: [PickRecommendation]

    enum CodingKeys: String, CodingKey {
        case assetClass = "asset_class"
        case regime
        case buyCount = "buy_count"
        case cashAllocationPct = "cash_allocation_pct"
        case stanceLabelKR = "stance_label_kr"
        case stanceSummary = "stance_summary"
        case picks
    }
}

struct Top3Response: Codable {
    let generatedAt: String
    let asOfDate: String
    let dataSource: String
    let marketRegimes: [MarketRegimeInfo]
    let picks: [PickRecommendation]
    let assetClassPicks: [AssetClassPicks]
    let disclaimer: String

    enum CodingKeys: String, CodingKey {
        case generatedAt = "generated_at"
        case asOfDate = "as_of_date"
        case dataSource = "data_source"
        case marketRegimes = "market_regimes"
        case picks
        case assetClassPicks = "asset_class_picks"
        case disclaimer
    }

    init(
        generatedAt: String,
        asOfDate: String,
        dataSource: String,
        marketRegimes: [MarketRegimeInfo],
        picks: [PickRecommendation],
        assetClassPicks: [AssetClassPicks] = [],
        disclaimer: String
    ) {
        self.generatedAt = generatedAt
        self.asOfDate = asOfDate
        self.dataSource = dataSource
        self.marketRegimes = marketRegimes
        self.picks = picks
        self.assetClassPicks = assetClassPicks
        self.disclaimer = disclaimer
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        generatedAt = try c.decode(String.self, forKey: .generatedAt)
        asOfDate = try c.decode(String.self, forKey: .asOfDate)
        dataSource = try c.decode(String.self, forKey: .dataSource)
        marketRegimes = try c.decode([MarketRegimeInfo].self, forKey: .marketRegimes)
        picks = try c.decode([PickRecommendation].self, forKey: .picks)
        disclaimer = try c.decode(String.self, forKey: .disclaimer)

        if let sections = try c.decodeIfPresent([AssetClassPicks].self, forKey: .assetClassPicks), !sections.isEmpty {
            assetClassPicks = sections
        } else {
            // Fallback for older API payloads that only return unified `picks`
            var fallback: [AssetClassPicks] = []
            for ac in AssetClass.allCases {
                let matching = picks.filter { $0.assetClass == ac }
                guard !matching.isEmpty else { continue }
                let regime = marketRegimes.first(where: { $0.assetClass == ac })
                    ?? MarketRegimeInfo(
                        assetClass: ac,
                        regime: .sideways,
                        labelKR: "중립",
                        benchmarkSymbol: "",
                        trendScore: 0,
                        volatilityPercentile: 50
                    )
                let buys = matching.filter { !$0.isCashHold }.count
                let cashPct = matching.filter { $0.isCashHold }.reduce(0.0) { $0 + $1.allocationPct }
                fallback.append(
                    AssetClassPicks(
                        assetClass: ac,
                        regime: regime,
                        buyCount: buys,
                        cashAllocationPct: cashPct,
                        stanceLabelKR: buys > 0 ? "매수 \(buys)종목" : "현금보유",
                        stanceSummary: "",
                        picks: matching
                    )
                )
            }
            assetClassPicks = fallback
        }
    }
}

struct AssetClassPerformance: Codable, Identifiable {
    var id: String { assetClass.rawValue }
    let assetClass: AssetClass
    let trades: Int
    let winRatePct: Double
    let avgReturnPct: Double

    enum CodingKeys: String, CodingKey {
        case assetClass = "asset_class"
        case trades
        case winRatePct = "win_rate_pct"
        case avgReturnPct = "avg_return_pct"
    }
}

struct BacktestReport: Codable {
    let generatedAt: String
    let periodStart: String
    let periodEnd: String
    let dataSource: String
    let totalTrades: Int
    let winRatePct: Double
    let avgReturnPerTradePct: Double
    let cumulativeReturnPct: Double
    let annualizedSharpe: Double
    let maxDrawdownPct: Double
    let avgHoldingDays: Double
    let profitFactor: Double
    let exitBreakdown: [String: Int]
    let byAssetClass: [AssetClassPerformance]

    enum CodingKeys: String, CodingKey {
        case generatedAt = "generated_at"
        case periodStart = "period_start"
        case periodEnd = "period_end"
        case dataSource = "data_source"
        case totalTrades = "total_trades"
        case winRatePct = "win_rate_pct"
        case avgReturnPerTradePct = "avg_return_per_trade_pct"
        case cumulativeReturnPct = "cumulative_return_pct"
        case annualizedSharpe = "annualized_sharpe"
        case maxDrawdownPct = "max_drawdown_pct"
        case avgHoldingDays = "avg_holding_days"
        case profitFactor = "profit_factor"
        case exitBreakdown = "exit_breakdown"
        case byAssetClass = "by_asset_class"
    }
}

enum PriceFormatter {
    private static let krwFormatter: NumberFormatter = {
        let f = NumberFormatter()
        f.numberStyle = .decimal
        f.maximumFractionDigits = 0
        return f
    }()

    static func format(_ value: Double, currency: String) -> String {
        if currency == "KRW" {
            let formatted = krwFormatter.string(from: NSNumber(value: value)) ?? "\(Int(value))"
            return "₩\(formatted)"
        }
        if value >= 1000 {
            return String(format: "$%.1f", value)
        } else if value >= 10 {
            return String(format: "$%.2f", value)
        } else if value >= 1 {
            return String(format: "$%.3f", value)
        } else {
            return String(format: "$%.4f", value)
        }
    }
}

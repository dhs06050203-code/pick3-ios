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

struct PickRecommendation: Codable, Identifiable {
    var id: String { "\(rank)-\(ticker)" }
    let rank: Int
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

    enum CodingKeys: String, CodingKey {
        case rank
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

struct Top3Response: Codable {
    let generatedAt: String
    let asOfDate: String
    let dataSource: String
    let marketRegimes: [MarketRegimeInfo]
    let picks: [PickRecommendation]
    let disclaimer: String

    enum CodingKeys: String, CodingKey {
        case generatedAt = "generated_at"
        case asOfDate = "as_of_date"
        case dataSource = "data_source"
        case marketRegimes = "market_regimes"
        case picks
        case disclaimer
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

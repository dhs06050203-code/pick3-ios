import XCTest
@testable import Pick3

final class PickModelsTests: XCTestCase {
    func testTop3ResponseDecoding() throws {
        let json = """
        {
          "generated_at": "2026-12-08T12:00:00Z",
          "as_of_date": "2026-12-08",
          "data_source": "Yahoo Finance",
          "market_regimes": [
            {
              "asset_class": "US_STOCK",
              "regime": "BULL_TREND",
              "label_kr": "상승 추세장",
              "benchmark_symbol": "SPY",
              "trend_score": 0.45,
              "volatility_percentile": 32.0
            }
          ],
          "picks": [
            {
              "rank": 1,
              "ticker": "NVDA",
              "display_symbol": "NVDA",
              "name": "NVIDIA",
              "asset_class": "US_STOCK",
              "currency": "USD",
              "sector": "Semiconductors",
              "current_price": 142.8,
              "buy_price": 140.5,
              "buy_zone_low": 138.9,
              "buy_zone_high": 141.6,
              "buy_discount_pct": -1.61,
              "holding_days_min": 10,
              "holding_days_max": 18,
              "holding_period_label": "10~18일",
              "target_sell_price": 158.9,
              "expected_return_pct": 13.1,
              "stop_loss_price": 133.2,
              "stop_loss_pct": -5.2,
              "risk_reward_ratio": 2.52,
              "target_sell_date": "2026-12-29",
              "trailing_stop_pct": 4.2,
              "sell_timing_summary": "목표가 도달 또는 12/29 청산 · 손익비 2.5:1",
              "exit_strategy_detail": "목표가 도달 시 익절",
              "conviction_score": 88.4,
              "win_probability_pct": 71.2,
              "expected_sharpe": 2.34,
              "regime": "BULL_TREND",
              "rationale_points": ["근거 1", "근거 2", "근거 3"],
              "factor_breakdown": {
                "momentum": 91.0,
                "entry_timing": 78.0,
                "money_flow": 84.0,
                "volatility_quality": 72.0,
                "relative_strength": 87.0,
                "ml_prediction": 92.0
              }
            }
          ],
          "disclaimer": "참고 정보입니다."
        }
        """
        let data = try XCTUnwrap(json.data(using: .utf8))
        let decoded = try JSONDecoder().decode(Top3Response.self, from: data)
        XCTAssertEqual(decoded.picks.count, 1)
        XCTAssertEqual(decoded.picks[0].ticker, "NVDA")
        XCTAssertEqual(decoded.picks[0].holdingPeriodLabel, "10~18일")
        XCTAssertEqual(decoded.picks[0].formattedPrice(140.5), "$140.50")
    }
}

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
        XCTAssertEqual(decoded.picks[0].action, .buy)
        XCTAssertEqual(decoded.picks[0].holdingPeriodLabel, "10~18일")
        XCTAssertEqual(decoded.picks[0].formattedPrice(140.5), "$140.50")
        XCTAssertEqual(decoded.assetClassPicks.count, 1)
    }

    func testAssetClassPicksAndCashHoldDecoding() throws {
        let json = """
        {
          "generated_at": "2026-12-15T12:00:00Z",
          "as_of_date": "2026-12-15",
          "data_source": "Yahoo Finance",
          "market_regimes": [
            {
              "asset_class": "CRYPTO",
              "regime": "HIGH_VOL_BEAR",
              "label_kr": "고변동성 하락장",
              "benchmark_symbol": "BTC-USD",
              "trend_score": -0.42,
              "volatility_percentile": 82.0
            }
          ],
          "picks": [],
          "asset_class_picks": [
            {
              "asset_class": "CRYPTO",
              "regime": {
                "asset_class": "CRYPTO",
                "regime": "HIGH_VOL_BEAR",
                "label_kr": "고변동성 하락장",
                "benchmark_symbol": "BTC-USD",
                "trend_score": -0.42,
                "volatility_percentile": 82.0
              },
              "buy_count": 0,
              "cash_allocation_pct": 100.0,
              "stance_label_kr": "전액 현금보유 (관망)",
              "stance_summary": "현재 매수 타이밍이 아닙니다.",
              "picks": [
                {
                  "rank": 1,
                  "action": "HOLD_CASH",
                  "allocation_pct": 100.0,
                  "ticker": "CASH-CRYPTO",
                  "display_symbol": "CASH",
                  "name": "현금 보유 (전액 관망)",
                  "asset_class": "CRYPTO",
                  "currency": "USD",
                  "sector": "현금성 자산 · 관망",
                  "current_price": 1.0,
                  "buy_price": 1.0,
                  "buy_zone_low": 1.0,
                  "buy_zone_high": 1.0,
                  "buy_discount_pct": 0.0,
                  "holding_days_min": 5,
                  "holding_days_max": 15,
                  "holding_period_label": "추세 회복 시까지",
                  "target_sell_price": 1.0,
                  "expected_return_pct": 0.0,
                  "stop_loss_price": 1.0,
                  "stop_loss_pct": 0.0,
                  "risk_reward_ratio": 0.0,
                  "target_sell_date": "2026-12-22",
                  "trailing_stop_pct": 0.0,
                  "sell_timing_summary": "전액 현금 보유",
                  "exit_strategy_detail": "추세 회복 대기",
                  "conviction_score": 88.0,
                  "win_probability_pct": 100.0,
                  "expected_sharpe": 0.0,
                  "regime": "HIGH_VOL_BEAR",
                  "rationale_points": ["근거 1", "근거 2", "근거 3"],
                  "factor_breakdown": {
                    "momentum": 20.0,
                    "entry_timing": 25.0,
                    "money_flow": 35.0,
                    "volatility_quality": 95.0,
                    "relative_strength": 50.0,
                    "ml_prediction": 30.0
                  },
                  "timing_signals": {
                    "wyckoff_phase": "DISTRIBUTION_D",
                    "wyckoff_event": "SOW",
                    "wyckoff_label_kr": "분산 Phase D · 약세 이탈(SOW)",
                    "wyckoff_bias": "BEARISH",
                    "harmonic_pattern": "NONE",
                    "harmonic_direction": "NEUTRAL",
                    "harmonic_label_kr": "하모닉 패턴 없음",
                    "harmonic_match_quality": 0.0,
                    "harmonic_prz_low": null,
                    "harmonic_prz_high": null,
                    "timing_score": -0.9,
                    "summary_kr": "와이코프: 분산 Phase D · 약세 이탈(SOW)"
                  }
                }
              ]
            }
          ],
          "disclaimer": "참고 정보입니다."
        }
        """
        let data = try XCTUnwrap(json.data(using: .utf8))
        let decoded = try JSONDecoder().decode(Top3Response.self, from: data)
        XCTAssertEqual(decoded.assetClassPicks.count, 1)
        let crypto = decoded.assetClassPicks[0]
        XCTAssertEqual(crypto.buyCount, 0)
        XCTAssertEqual(crypto.cashAllocationPct, 100.0)
        XCTAssertTrue(crypto.picks[0].isCashHold)
        XCTAssertEqual(crypto.picks[0].action, .holdCash)
        XCTAssertEqual(crypto.picks[0].timingSignals?.wyckoffEvent, "SOW")
    }
}

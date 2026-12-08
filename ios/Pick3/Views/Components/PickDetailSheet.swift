import SwiftUI

struct PickDetailSheet: View {
    let pick: PickRecommendation
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    // Header Summary
                    HStack(alignment: .top) {
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(spacing: 6) {
                                Text(pick.assetClass.labelKR)
                                    .font(.caption.weight(.bold))
                                    .foregroundStyle(pick.assetClass.badgeColor)
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 3)
                                    .background(pick.assetClass.badgeColor.opacity(0.14), in: Capsule())
                                Text("\(pick.displaySymbol) · \(pick.sector)")
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                            }
                            Text(pick.name)
                                .font(.title2.weight(.bold))
                        }

                        Spacer()

                        VStack(alignment: .trailing, spacing: 2) {
                            Text("현재가")
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                            Text(pick.formattedPrice(pick.currentPrice))
                                .font(.headline.weight(.bold))
                        }
                    }

                    // Risk-Reward Bar
                    RiskRewardBarView(pick: pick)

                    // Key Execution Plan Box
                    VStack(alignment: .leading, spacing: 10) {
                        Text("매수·보유·매도 실행 가이드")
                            .font(.subheadline.weight(.bold))

                        LabeledRow(label: "매수추천 구간", value: "\(pick.formattedPrice(pick.buyZoneLow)) ~ \(pick.formattedPrice(pick.buyZoneHigh))")
                        LabeledRow(label: "추천 보유기간", value: "\(pick.holdingPeriodLabel) (목표 청산일 \(pick.targetSellDate))")
                        LabeledRow(label: "보정 승률 / 기대 샤프", value: String(format: "%.0f%%  ·  Sharpe %.2f", pick.winProbabilityPct, pick.expectedSharpe))
                        LabeledRow(label: "트레일링 스탑", value: String(format: "고점 대비 -%.1f%%", pick.trailingStopPct))

                        Divider()

                        Text(pick.exitStrategyDetail)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                            .lineSpacing(4)
                    }
                    .padding(16)
                    .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))

                    // 3-Line AI/Quant Rationale
                    VStack(alignment: .leading, spacing: 10) {
                        Text("AI 퀀트 선정 근거")
                            .font(.subheadline.weight(.bold))

                        ForEach(Array(pick.rationalePoints.enumerated()), id: \.offset) { idx, point in
                            HStack(alignment: .top, spacing: 8) {
                                Text("\(idx + 1)")
                                    .font(.caption2.weight(.bold))
                                    .foregroundStyle(.white)
                                    .frame(width: 18, height: 18)
                                    .background(Color.accentColor, in: Circle())
                                Text(point)
                                    .font(.footnote)
                                    .foregroundStyle(.primary)
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                        }
                    }
                    .padding(16)
                    .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))

                    // Factor Breakdown Bars
                    VStack(alignment: .leading, spacing: 10) {
                        Text("정량 팩터 & ML 스코어 분해")
                            .font(.subheadline.weight(.bold))

                        FactorBarRow(label: "ML 다중시계열 예측", score: pick.factorBreakdown.mlPrediction, color: .purple)
                        FactorBarRow(label: "위험조정 모멘텀", score: pick.factorBreakdown.momentum, color: .blue)
                        FactorBarRow(label: "눌림목 진입 타이밍", score: pick.factorBreakdown.entryTiming, color: .teal)
                        FactorBarRow(label: "거래량·수급 유입", score: pick.factorBreakdown.moneyFlow, color: .orange)
                        FactorBarRow(label: "변동성 안정성", score: pick.factorBreakdown.volatilityQuality, color: .mint)
                        FactorBarRow(label: "시장 대비 상대강도", score: pick.factorBreakdown.relativeStrength, color: .indigo)
                    }
                    .padding(16)
                    .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                }
                .padding()
            }
            .background(Color(.systemGroupedBackground))
            .navigationTitle("종목 상세 전략")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("닫기") { dismiss() }
                }
            }
        }
    }
}

private struct LabeledRow: View {
    let label: String
    let value: String

    var body: some View {
        HStack {
            Text(label)
                .font(.caption)
                .foregroundStyle(.secondary)
            Spacer()
            Text(value)
                .font(.caption.weight(.semibold))
                .foregroundStyle(.primary)
        }
    }
}

private struct FactorBarRow: View {
    let label: String
    let score: Double
    let color: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(label)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
                Text(String(format: "%.0f", score))
                    .font(.caption.weight(.bold))
            }
            GeometryReader { geo in
                ZStack(alignment: .leading) {
                    Capsule().fill(color.opacity(0.15))
                    Capsule()
                        .fill(color)
                        .frame(width: geo.size.width * min(max(score / 100.0, 0.05), 1.0))
                }
            }
            .frame(height: 7)
        }
    }
}

#Preview {
    PickDetailSheet(pick: PreviewFixtures.sampleTop3.picks[0])
}

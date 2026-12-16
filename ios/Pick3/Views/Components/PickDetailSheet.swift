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
                            Text(pick.isCashHold ? "권장 현금비중" : "현재가")
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                            Text(pick.isCashHold ? "\(Int(pick.allocationPct.rounded()))%" : pick.formattedPrice(pick.currentPrice))
                                .font(.headline.weight(.bold))
                                .foregroundStyle(pick.isCashHold ? .indigo : .primary)
                        }
                    }

                    if !pick.isCashHold {
                        // Risk-Reward Bar
                        RiskRewardBarView(pick: pick)
                    }

                    // Key Execution Plan Box
                    VStack(alignment: .leading, spacing: 10) {
                        Text(pick.isCashHold ? "현금보유 · 재진입 대기 가이드" : "매수·보유·매도 실행 가이드")
                            .font(.subheadline.weight(.bold))

                        if pick.isCashHold {
                            LabeledRow(label: "권장 현금 비중", value: "\(Int(pick.allocationPct.rounded()))% (\(pick.currency == "KRW" ? "원화·CMA" : "달러·MMF"))")
                            LabeledRow(label: "대기 기준", value: "\(pick.holdingPeriodLabel) (다음 점검일 \(pick.targetSellDate))")
                            LabeledRow(label: "방어 확신도", value: String(format: "%.0f점", pick.convictionScore))
                        } else {
                            LabeledRow(label: "매수추천 구간", value: "\(pick.formattedPrice(pick.buyZoneLow)) ~ \(pick.formattedPrice(pick.buyZoneHigh))")
                            LabeledRow(label: "추천 보유기간", value: "\(pick.holdingPeriodLabel) (목표 청산일 \(pick.targetSellDate))")
                            LabeledRow(label: "보정 승률 / 기대 샤프", value: String(format: "%.0f%%  ·  Sharpe %.2f", pick.winProbabilityPct, pick.expectedSharpe))
                            LabeledRow(label: "트레일링 스탑", value: String(format: "고점 대비 -%.1f%%", pick.trailingStopPct))
                        }

                        Divider()

                        Text(pick.exitStrategyDetail)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                            .lineSpacing(4)
                    }
                    .padding(16)
                    .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))

                    // Wyckoff & Harmonic Timing Analysis Box
                    if let timing = pick.timingSignals {
                        VStack(alignment: .leading, spacing: 10) {
                            HStack(spacing: 6) {
                                Image(systemName: "waveform.path.ecg")
                                    .font(.subheadline.weight(.semibold))
                                    .foregroundStyle(.purple)
                                Text("와이코프 & 하모닉 타이밍 분석")
                                    .font(.subheadline.weight(.bold))
                            }

                            LabeledRow(label: "와이코프 국면·이벤트", value: timing.wyckoffLabelKR)

                            if timing.hasHarmonic {
                                LabeledRow(
                                    label: "하모닉 패턴",
                                    value: "\(timing.harmonicLabelKR) (일치도 \(Int(timing.harmonicMatchQuality.rounded()))%)"
                                )
                                if let low = timing.harmonicPrzLow, let high = timing.harmonicPrzHigh {
                                    LabeledRow(
                                        label: "하모닉 PRZ 반전 구간",
                                        value: "\(pick.formattedPrice(low)) ~ \(pick.formattedPrice(high))"
                                    )
                                }
                            } else {
                                LabeledRow(label: "하모닉 패턴", value: "현재 구간 패턴 없음")
                            }

                            LabeledRow(
                                label: "종합 타이밍 점수",
                                value: String(format: "%+.2f", timing.timingScore)
                            )
                        }
                        .padding(16)
                        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                    }

                    // 3-Line AI/Quant Rationale
                    VStack(alignment: .leading, spacing: 10) {
                        Text(pick.isCashHold ? "현금보유 판단 근거" : "AI 퀀트 선정 근거")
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

                    if !pick.isCashHold {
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
                }
                .padding()
            }
            .background(Color(.systemGroupedBackground))
            .navigationTitle(pick.isCashHold ? "현금보유 전략" : "종목 상세 전략")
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

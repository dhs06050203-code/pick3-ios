import SwiftUI

struct PickCardView: View {
    let pick: PickRecommendation

    var body: some View {
        if pick.isCashHold {
            cashHoldCard
        } else {
            buyPickCard
        }
    }

    private var cashHoldCard: some View {
        let cashPctInt = Int(pick.allocationPct.rounded())
        return VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .center, spacing: 12) {
                Image(systemName: "banknote.fill")
                    .font(.system(size: 13, weight: .bold))
                    .foregroundStyle(.white)
                    .frame(width: 28, height: 28)
                    .background(
                        LinearGradient(colors: [.indigo, .slateAccent], startPoint: .topLeading, endPoint: .bottomTrailing),
                        in: Circle()
                    )

                VStack(alignment: .leading, spacing: 3) {
                    HStack(spacing: 6) {
                        Text(pick.assetClass.labelKR)
                            .font(.caption2.weight(.bold))
                            .foregroundStyle(pick.assetClass.badgeColor)
                            .padding(.horizontal, 7)
                            .padding(.vertical, 2)
                            .background(pick.assetClass.badgeColor.opacity(0.14), in: Capsule())

                        Text("관망 · 현금보유")
                            .font(.caption2.weight(.bold))
                            .foregroundStyle(.indigo)
                            .padding(.horizontal, 7)
                            .padding(.vertical, 2)
                            .background(Color.indigo.opacity(0.14), in: Capsule())
                    }

                    Text(pick.name)
                        .font(.title3.weight(.bold))
                        .foregroundStyle(.primary)
                        .lineLimit(1)
                }

                Spacer()

                ConvictionRing(score: pick.convictionScore, label: "방어")
            }

            Divider()

            HStack(spacing: 8) {
                MetricCell(
                    title: "권장 현금비중",
                    value: "\(cashPctInt)%",
                    subtext: pick.currency == "KRW" ? "원화·CMA 대기" : "달러·MMF 대기",
                    valueColor: .indigo,
                    subColor: .secondary
                )

                Divider().frame(height: 36)

                MetricCell(
                    title: "대기 기준",
                    value: pick.holdingPeriodLabel,
                    subtext: "\(pick.shortSellDate) 재점검",
                    valueColor: .primary,
                    subColor: .secondary
                )

                Divider().frame(height: 36)

                MetricCell(
                    title: "포지션 전략",
                    value: "매수 보류",
                    subtext: "원금 방어 우선",
                    valueColor: .secondary,
                    subColor: .secondary
                )
            }

            HStack(spacing: 6) {
                Image(systemName: "shield.lefthalf.filled")
                    .font(.caption)
                    .foregroundStyle(.indigo)
                Text(pick.sellTimingSummary)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                Spacer()
                Image(systemName: "chevron.right")
                    .font(.caption2.weight(.semibold))
                    .foregroundStyle(.tertiary)
            }
            .padding(.top, 2)
        }
        .padding(18)
        .background(
            RoundedRectangle(cornerRadius: 22, style: .continuous)
                .fill(Color(.secondarySystemGroupedBackground))
                .overlay(
                    RoundedRectangle(cornerRadius: 22, style: .continuous)
                        .stroke(Color.indigo.opacity(0.28), lineWidth: 1)
                )
                .shadow(color: .black.opacity(0.05), radius: 10, x: 0, y: 4)
        )
    }

    private var buyPickCard: some View {
        VStack(alignment: .leading, spacing: 14) {
            // Header: Rank + Asset Badge + Name + Conviction Ring
            HStack(alignment: .center, spacing: 12) {
                Text("#\(pick.rank)")
                    .font(.system(size: 13, weight: .heavy, design: .rounded))
                    .foregroundStyle(.white)
                    .frame(width: 28, height: 28)
                    .background(rankGradient, in: Circle())

                VStack(alignment: .leading, spacing: 3) {
                    HStack(spacing: 6) {
                        Text(pick.assetClass.labelKR)
                            .font(.caption2.weight(.bold))
                            .foregroundStyle(pick.assetClass.badgeColor)
                            .padding(.horizontal, 7)
                            .padding(.vertical, 2)
                            .background(pick.assetClass.badgeColor.opacity(0.14), in: Capsule())

                        Text(pick.displaySymbol)
                            .font(.caption.weight(.semibold))
                            .foregroundStyle(.secondary)
                    }

                    Text(pick.name)
                        .font(.title3.weight(.bold))
                        .foregroundStyle(.primary)
                        .lineLimit(1)
                }

                Spacer()

                ConvictionRing(score: pick.convictionScore)
            }

            Divider()

            // Core 3-Column Metrics: 매수추천가격 | 보유기간 | 매도시점
            HStack(spacing: 8) {
                MetricCell(
                    title: "매수추천가",
                    value: pick.formattedPrice(pick.buyPrice),
                    subtext: String(format: "현재가 %+.1f%%", pick.buyDiscountPct),
                    valueColor: .primary,
                    subColor: .secondary
                )

                Divider().frame(height: 36)

                MetricCell(
                    title: "보유기간",
                    value: pick.holdingPeriodLabel,
                    subtext: "\(pick.shortSellDate) 예정",
                    valueColor: .primary,
                    subColor: .secondary
                )

                Divider().frame(height: 36)

                MetricCell(
                    title: "매도시점(목표)",
                    value: pick.formattedPrice(pick.targetSellPrice),
                    subtext: String(format: "+%.1f%%", pick.expectedReturnPct),
                    valueColor: .green,
                    subColor: .green
                )
            }

            // Wyckoff & Harmonic Timing Pills (when detected)
            if let timing = pick.timingSignals {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 6) {
                        HStack(spacing: 4) {
                            Image(systemName: "waveform.path.ecg")
                                .font(.system(size: 10, weight: .semibold))
                            Text(timing.wyckoffLabelKR)
                                .font(.caption2.weight(.semibold))
                        }
                        .foregroundStyle(timing.wyckoffColor)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 4)
                        .background(timing.wyckoffColor.opacity(0.12), in: Capsule())

                        if timing.hasHarmonic {
                            HStack(spacing: 4) {
                                Image(systemName: "point.3.connected.trianglepath.dotted")
                                    .font(.system(size: 10, weight: .semibold))
                                Text("\(timing.harmonicLabelKR) \(Int(timing.harmonicMatchQuality.rounded()))%")
                                    .font(.caption2.weight(.semibold))
                            }
                            .foregroundStyle(timing.harmonicColor)
                            .padding(.horizontal, 8)
                            .padding(.vertical, 4)
                            .background(timing.harmonicColor.opacity(0.12), in: Capsule())
                        }
                    }
                }
            }

            // Footer: concise exit rule + tap hint
            HStack(spacing: 6) {
                Image(systemName: "shield.checkered")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Text(pick.sellTimingSummary)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                Spacer()
                Image(systemName: "chevron.right")
                    .font(.caption2.weight(.semibold))
                    .foregroundStyle(.tertiary)
            }
            .padding(.top, 2)
        }
        .padding(18)
        .background(
            RoundedRectangle(cornerRadius: 22, style: .continuous)
                .fill(Color(.secondarySystemGroupedBackground))
                .shadow(color: .black.opacity(0.06), radius: 10, x: 0, y: 4)
        )
    }

    private var rankGradient: LinearGradient {
        switch pick.rank {
        case 1:
            return LinearGradient(colors: [.orange, .pink], startPoint: .topLeading, endPoint: .bottomTrailing)
        case 2:
            return LinearGradient(colors: [.blue, .indigo], startPoint: .topLeading, endPoint: .bottomTrailing)
        default:
            return LinearGradient(colors: [.teal, .mint], startPoint: .topLeading, endPoint: .bottomTrailing)
        }
    }
}

private struct MetricCell: View {
    let title: String
    let value: String
    let subtext: String
    let valueColor: Color
    let subColor: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(title)
                .font(.caption2.weight(.medium))
                .foregroundStyle(.secondary)
            Text(value)
                .font(.subheadline.weight(.bold))
                .foregroundStyle(valueColor)
                .lineLimit(1)
                .minimumScaleFactor(0.75)
            Text(subtext)
                .font(.caption2.weight(.medium))
                .foregroundStyle(subColor)
                .lineLimit(1)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

private struct ConvictionRing: View {
    let score: Double
    var label: String = "확신"

    private var progress: Double { min(max(score / 100.0, 0.0), 1.0) }
    private var ringColor: Color {
        if label == "방어" { return .indigo }
        if score >= 82 { return .green }
        if score >= 70 { return .blue }
        return .orange
    }

    var body: some View {
        ZStack {
            Circle()
                .stroke(ringColor.opacity(0.18), lineWidth: 4.5)
            Circle()
                .trim(from: 0, to: progress)
                .stroke(ringColor, style: StrokeStyle(lineWidth: 4.5, lineCap: .round))
                .rotationEffect(.degrees(-90))
            VStack(spacing: -2) {
                Text("\(Int(score.rounded()))")
                    .font(.system(size: 13, weight: .bold, design: .rounded))
                Text(label)
                    .font(.system(size: 8, weight: .medium))
                    .foregroundStyle(.secondary)
            }
        }
        .frame(width: 44, height: 44)
    }
}

private extension Color {
    static let slateAccent = Color(red: 0.36, green: 0.42, blue: 0.56)
}

#Preview {
    ScrollView {
        PickCardView(pick: PreviewFixtures.sampleTop3.picks[0])
            .padding()
    }
    .background(Color(.systemGroupedBackground))
}

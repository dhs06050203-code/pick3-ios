import SwiftUI

struct RiskRewardBarView: View {
    let pick: PickRecommendation

    private var minVal: Double { pick.stopLossPrice }
    private var maxVal: Double { pick.targetSellPrice }
    private var span: Double { max(maxVal - minVal, 1e-6) }

    private func normalized(_ price: Double) -> CGFloat {
        CGFloat(min(max((price - minVal) / span, 0.0), 1.0))
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("가격 시나리오 (손절 ↔ 매수 ↔ 목표매도)")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.secondary)
                Spacer()
                Text(String(format: "손익비 %.1f : 1", pick.riskRewardRatio))
                    .font(.caption.weight(.bold))
                    .foregroundStyle(.green)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 3)
                    .background(Color.green.opacity(0.14), in: Capsule())
            }

            GeometryReader { geo in
                let width = geo.size.width
                let buyX = normalized(pick.buyPrice) * width
                let curX = normalized(pick.currentPrice) * width

                ZStack(alignment: .leading) {
                    // Base bar: red (stop->buy) + green (buy->target)
                    HStack(spacing: 0) {
                        Rectangle()
                            .fill(Color.red.opacity(0.35))
                            .frame(width: max(buyX, 8))
                        Rectangle()
                            .fill(Color.green.opacity(0.42))
                    }
                    .frame(height: 10)
                    .clipShape(Capsule())

                    // Recommended buy marker
                    Circle()
                        .fill(Color.accentColor)
                        .frame(width: 16, height: 16)
                        .overlay(Circle().stroke(.white, lineWidth: 2))
                        .position(x: min(max(buyX, 8), width - 8), y: 10)

                    // Current price subtle marker
                    RoundedRectangle(cornerRadius: 2)
                        .fill(Color.primary.opacity(0.75))
                        .frame(width: 3, height: 18)
                        .position(x: min(max(curX, 4), width - 4), y: 10)
                }
            }
            .frame(height: 20)

            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text("손절가")
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                    Text(pick.formattedPrice(pick.stopLossPrice))
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.red)
                    Text(String(format: "%.1f%%", pick.stopLossPct))
                        .font(.caption2)
                        .foregroundStyle(.red.opacity(0.8))
                }

                Spacer()

                VStack(alignment: .center, spacing: 2) {
                    Text("매수추천가")
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                    Text(pick.formattedPrice(pick.buyPrice))
                        .font(.caption.weight(.bold))
                        .foregroundStyle(.primary)
                    Text(String(format: "현재가 대비 %+.1f%%", pick.buyDiscountPct))
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                }

                Spacer()

                VStack(alignment: .trailing, spacing: 2) {
                    Text("목표매도가")
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                    Text(pick.formattedPrice(pick.targetSellPrice))
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.green)
                    Text(String(format: "+%.1f%%", pick.expectedReturnPct))
                        .font(.caption2)
                        .foregroundStyle(.green)
                }
            }
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }
}

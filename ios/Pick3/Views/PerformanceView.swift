import SwiftUI

struct PerformanceView: View {
    let report: BacktestReport?
    let isLoading: Bool
    let onRefresh: () async -> Void
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                if isLoading && report == nil {
                    ProgressView("Walk-Forward 백테스트 집계 중...")
                        .padding(.top, 80)
                } else if let report {
                    VStack(alignment: .leading, spacing: 16) {
                        Text("Purged Walk-Forward 백테스트")
                            .font(.headline)
                        Text("검증 기간: \(report.periodStart) ~ \(report.periodEnd) · 수수료/슬리피지 반영")
                            .font(.caption)
                            .foregroundStyle(.secondary)

                        LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 12) {
                            StatTile(title: "승률 (Win Rate)", value: String(format: "%.1f%%", report.winRatePct), accent: .green)
                            StatTile(title: "연환산 샤프지수", value: String(format: "%.2f", report.annualizedSharpe), accent: .blue)
                            StatTile(title: "누적 수익률", value: String(format: "%+.1f%%", report.cumulativeReturnPct), accent: report.cumulativeReturnPct >= 0 ? .green : .red)
                            StatTile(title: "최대 낙폭 (MDD)", value: String(format: "%.1f%%", report.maxDrawdownPct), accent: .red)
                            StatTile(title: "손익비 (Profit Factor)", value: String(format: "%.2f", report.profitFactor), accent: .purple)
                            StatTile(title: "평균 보유기간", value: String(format: "%.1f일", report.avgHoldingDays), accent: .orange)
                        }

                        // Asset class breakdown
                        VStack(alignment: .leading, spacing: 10) {
                            Text("자산군별 검증 성과")
                                .font(.subheadline.weight(.bold))

                            ForEach(report.byAssetClass) { row in
                                HStack {
                                    Text(row.assetClass.labelKR)
                                        .font(.caption.weight(.bold))
                                        .foregroundStyle(row.assetClass.badgeColor)
                                        .frame(width: 64, alignment: .leading)
                                    Text("\(row.trades)건")
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                    Spacer()
                                    Text(String(format: "승률 %.0f%%", row.winRatePct))
                                        .font(.caption.weight(.medium))
                                    Text(String(format: "%+.2f%%", row.avgReturnPct))
                                        .font(.caption.weight(.bold))
                                        .foregroundStyle(row.avgReturnPct >= 0 ? .green : .red)
                                        .frame(width: 64, alignment: .trailing)
                                }
                                .padding(.vertical, 4)
                            }
                        }
                        .padding(16)
                        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))

                        // Triple-barrier exit distribution
                        VStack(alignment: .leading, spacing: 8) {
                            Text("청산 유형 분포 (총 \(report.totalTrades)건)")
                                .font(.subheadline.weight(.bold))
                            HStack(spacing: 12) {
                                ExitPill(label: "목표 익절", count: report.exitBreakdown["TAKE_PROFIT"] ?? 0, color: .green)
                                ExitPill(label: "시간 청산", count: report.exitBreakdown["TIME_EXIT"] ?? 0, color: .blue)
                                ExitPill(label: "기계적 손절", count: report.exitBreakdown["STOP_LOSS"] ?? 0, color: .red)
                            }
                        }
                        .padding(16)
                        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                    }
                    .padding()
                }
            }
            .background(Color(.systemGroupedBackground))
            .navigationTitle("알고리즘 검증 리포트")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button {
                        Task { await onRefresh() }
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button("닫기") { dismiss() }
                }
            }
        }
    }
}

private struct StatTile: View {
    let title: String
    let value: String
    let accent: Color

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.caption)
                .foregroundStyle(.secondary)
            Text(value)
                .font(.title3.weight(.bold))
                .foregroundStyle(accent)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
    }
}

private struct ExitPill: View {
    let label: String
    let count: Int
    let color: Color

    var body: some View {
        VStack(spacing: 3) {
            Text("\(count)건")
                .font(.subheadline.weight(.bold))
                .foregroundStyle(color)
            Text(label)
                .font(.caption2)
                .foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 10)
        .background(color.opacity(0.10), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
    }
}

#Preview {
    PerformanceView(report: PreviewFixtures.sampleBacktest, isLoading: false, onRefresh: {})
}

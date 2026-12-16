import SwiftUI

private enum MarketFilter: String, CaseIterable, Identifiable {
    case all = "전체"
    case krStock = "국내주식"
    case usStock = "미국주식"
    case crypto = "코인"

    var id: String { rawValue }

    var assetClass: AssetClass? {
        switch self {
        case .all: return nil
        case .krStock: return .krStock
        case .usStock: return .usStock
        case .crypto: return .crypto
        }
    }
}

struct TodayPicksView: View {
    @State private var viewModel = PicksViewModel()
    @State private var editingURL = ""
    @State private var selectedFilter: MarketFilter = .all

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    // Demo mode banner if local backend isn't reachable yet
                    if viewModel.isUsingDemoMode {
                        HStack(spacing: 8) {
                            Image(systemName: "wifi.exclamationmark")
                                .foregroundStyle(.orange)
                            Text("백엔드 미연결 · 프리뷰 데모 데이터 표시 중 (우측 상단 설정에서 서버 주소 확인)")
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                        }
                        .padding(10)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(Color.orange.opacity(0.12), in: RoundedRectangle(cornerRadius: 12))
                    }

                    if let data = viewModel.response {
                        // Header Metadata & Market Regime Pills
                        VStack(alignment: .leading, spacing: 10) {
                            HStack {
                                Text("기준일 \(data.asOfDate)")
                                    .font(.caption.weight(.semibold))
                                    .foregroundStyle(.secondary)
                                Spacer()
                                Text("국내 3 · 미국 3 · 코인 3 (+현금보유)")
                                    .font(.caption2.weight(.semibold))
                                    .foregroundStyle(.secondary)
                            }

                            Picker("시장 선택", selection: $selectedFilter) {
                                ForEach(MarketFilter.allCases) { filter in
                                    Text(filter.rawValue).tag(filter)
                                }
                            }
                            .pickerStyle(.segmented)
                        }

                        // Per-Asset-Class 3-Slot Sections (BUY + Cash Hold)
                        let visibleSections = filteredSections(from: data)
                        VStack(spacing: 22) {
                            ForEach(visibleSections) { section in
                                VStack(alignment: .leading, spacing: 12) {
                                    // Market Section Header
                                    HStack(alignment: .center, spacing: 8) {
                                        Circle()
                                            .fill(section.assetClass.badgeColor)
                                            .frame(width: 9, height: 9)
                                        Text(section.assetClass.labelKR)
                                            .font(.headline.weight(.bold))

                                        HStack(spacing: 4) {
                                            Image(systemName: section.regime.regime.iconName)
                                                .font(.caption2)
                                                .foregroundStyle(section.regime.regime.tintColor)
                                            Text(section.regime.labelKR)
                                                .font(.caption2.weight(.semibold))
                                                .foregroundStyle(.secondary)
                                        }
                                        .padding(.horizontal, 8)
                                        .padding(.vertical, 4)
                                        .background(Color(.secondarySystemGroupedBackground), in: Capsule())

                                        Spacer()

                                        Text(section.stanceLabelKR)
                                            .font(.caption2.weight(.bold))
                                            .foregroundStyle(section.cashAllocationPct > 0 ? .indigo : .green)
                                            .padding(.horizontal, 8)
                                            .padding(.vertical, 4)
                                            .background(
                                                (section.cashAllocationPct > 0 ? Color.indigo : Color.green).opacity(0.13),
                                                in: Capsule()
                                            )
                                    }

                                    if section.cashAllocationPct > 0 && !section.stanceSummary.isEmpty {
                                        Text(section.stanceSummary)
                                            .font(.caption)
                                            .foregroundStyle(.secondary)
                                            .padding(.horizontal, 2)
                                    }

                                    VStack(spacing: 12) {
                                        ForEach(section.picks) { pick in
                                            Button {
                                                viewModel.selectedPick = pick
                                            } label: {
                                                PickCardView(pick: pick)
                                            }
                                            .buttonStyle(.plain)
                                        }
                                    }
                                }
                            }
                        }

                        // Algorithm Performance Transparency Button
                        Button {
                            viewModel.showPerformanceSheet = true
                            Task { await viewModel.loadPerformance() }
                        } label: {
                            HStack {
                                Image(systemName: "chart.line.uptrend.xyaxis")
                                    .foregroundStyle(.blue)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text("알고리즘 백테스트 성과 보기")
                                        .font(.subheadline.weight(.semibold))
                                        .foregroundStyle(.primary)
                                    Text("Purged Walk-Forward 승률 · 샤프지수 · 최대낙폭 검증")
                                        .font(.caption2)
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                Image(systemName: "chevron.right")
                                    .font(.caption)
                                    .foregroundStyle(.tertiary)
                            }
                            .padding(14)
                            .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                        }
                        .buttonStyle(.plain)

                        // Concise Legal Disclaimer
                        Text(data.disclaimer)
                            .font(.caption2)
                            .foregroundStyle(.tertiary)
                            .padding(.horizontal, 4)
                            .padding(.bottom, 12)

                    } else if viewModel.isLoading {
                        VStack(spacing: 14) {
                            ProgressView()
                                .scaleEffect(1.2)
                            Text("국내·미국·코인 80개 종목 정밀 분석 중...")
                                .font(.footnote)
                                .foregroundStyle(.secondary)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.top, 120)
                    }
                }
                .padding()
            }
            .background(Color(.systemGroupedBackground))
            .navigationTitle("Pick3")
            .refreshable {
                await viewModel.loadTop3(refresh: true)
            }
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    HStack(spacing: 12) {
                        Button {
                            Task { await viewModel.loadTop3(refresh: true) }
                        } label: {
                            Image(systemName: "arrow.clockwise")
                        }
                        .disabled(viewModel.isLoading)

                        Button {
                            editingURL = viewModel.serverURL
                            viewModel.showSettingsSheet = true
                        } label: {
                            Image(systemName: "slider.horizontal.3")
                        }
                    }
                }
            }
            .task {
                if viewModel.response == nil {
                    await viewModel.loadTop3()
                }
            }
            .sheet(item: $viewModel.selectedPick) { pick in
                PickDetailSheet(pick: pick)
            }
            .sheet(isPresented: $viewModel.showPerformanceSheet) {
                PerformanceView(
                    report: viewModel.performance,
                    isLoading: viewModel.isLoadingPerformance,
                    onRefresh: { await viewModel.loadPerformance(refresh: true) }
                )
            }
            .sheet(isPresented: $viewModel.showSettingsSheet) {
                NavigationStack {
                    Form {
                        Section("데이터 피드 / API 서버 주소") {
                            TextField("https://dhs06050203-code.github.io/pick3-ios", text: $editingURL)
                                .textInputAutocapitalization(.never)
                                .autocorrectionDisabled()
                                .keyboardType(.URL)
                        }
                        Section {
                            Text("기본값은 GitHub Actions가 매일 자동 갱신하는 무료 24시간 GitHub Pages 피드입니다. Mac 로컬 백엔드로 실시간 테스트할 때만 http://127.0.0.1:8000 또는 Mac IP를 입력하세요.")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                    }
                    .navigationTitle("서버 설정")
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button("취소") { viewModel.showSettingsSheet = false }
                        }
                        ToolbarItem(placement: .confirmationAction) {
                            Button("저장") {
                                viewModel.serverURL = editingURL
                                viewModel.showSettingsSheet = false
                                Task { await viewModel.loadTop3(refresh: true) }
                            }
                        }
                    }
                }
                .presentationDetents([.medium])
            }
        }
    }

    private func filteredSections(from data: Top3Response) -> [AssetClassPicks] {
        guard let targetClass = selectedFilter.assetClass else {
            return data.assetClassPicks
        }
        return data.assetClassPicks.filter { $0.assetClass == targetClass }
    }
}

#Preview {
    TodayPicksView()
}

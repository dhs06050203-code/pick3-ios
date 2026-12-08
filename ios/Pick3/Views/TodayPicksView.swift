import SwiftUI

struct TodayPicksView: View {
    @State private var viewModel = PicksViewModel()
    @State private var editingURL = ""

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
                                Text("국내 · 미국 · 코인 통합 Top 3")
                                    .font(.caption2.weight(.semibold))
                                    .foregroundStyle(.secondary)
                            }

                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 8) {
                                    ForEach(data.marketRegimes) { regime in
                                        HStack(spacing: 5) {
                                            Image(systemName: regime.regime.iconName)
                                                .font(.caption2)
                                                .foregroundStyle(regime.regime.tintColor)
                                            Text("\(regime.assetClass.labelKR) \(regime.labelKR)")
                                                .font(.caption2.weight(.semibold))
                                        }
                                        .padding(.horizontal, 10)
                                        .padding(.vertical, 6)
                                        .background(Color(.secondarySystemGroupedBackground), in: Capsule())
                                    }
                                }
                            }
                        }

                        // Exactly 3 High-Conviction Pick Cards
                        VStack(spacing: 14) {
                            ForEach(data.picks) { pick in
                                Button {
                                    viewModel.selectedPick = pick
                                } label: {
                                    PickCardView(pick: pick)
                                }
                                .buttonStyle(.plain)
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
}

#Preview {
    TodayPicksView()
}

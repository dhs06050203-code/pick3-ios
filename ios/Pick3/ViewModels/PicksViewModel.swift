import Foundation
import Observation

@MainActor
@Observable
final class PicksViewModel {
    private let client: PickAPIClient

    var response: Top3Response?
    var performance: BacktestReport?
    var isLoading = false
    var isLoadingPerformance = false
    var isUsingDemoMode = false
    var errorMessage: String?

    var selectedPick: PickRecommendation?
    var showPerformanceSheet = false
    var showSettingsSheet = false

    var serverURL: String {
        get { client.baseURLString }
        set { client.baseURLString = newValue }
    }

    init(client: PickAPIClient = PickAPIClient()) {
        self.client = client
    }

    func loadTop3(refresh: Bool = false) async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        do {
            let result = try await client.fetchTop3(refresh: refresh)
            self.response = result
            self.isUsingDemoMode = false
        } catch {
            self.errorMessage = error.localizedDescription
            // Keep screen usable with preview fixture if first load fails (e.g. backend not started yet)
            if self.response == nil {
                self.response = PreviewFixtures.sampleTop3
                self.isUsingDemoMode = true
            }
        }
    }

    func loadPerformance(refresh: Bool = false) async {
        isLoadingPerformance = true
        defer { isLoadingPerformance = false }

        do {
            let report = try await client.fetchPerformance(refresh: refresh)
            self.performance = report
        } catch {
            if self.performance == nil {
                self.performance = PreviewFixtures.sampleBacktest
            }
        }
    }
}

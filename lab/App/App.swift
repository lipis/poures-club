import SafariServices
import SwiftUI
import WebKit

/// An app that opens a link inside itself, the way that many do.
@main
struct LabApp: App {
  var body: some Scene {
    WindowGroup { Opener().ignoresSafeArea() }
  }
}

struct Opener: UIViewControllerRepresentable {
  func makeUIViewController(context: Context) -> UIViewController { OpenerController() }
  func updateUIViewController(_ controller: UIViewController, context: Context) {}
}

final class OpenerController: UIViewController {
  override func viewDidAppear(_ animated: Bool) {
    super.viewDidAppear(animated)
    guard presentedViewController == nil else { return }
    let link = ProcessInfo.processInfo.environment["LAB_LINK"] ?? "http://localhost:8123/"
    present(SFSafariViewController(url: URL(string: link)!), animated: false)
  }
}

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
    guard presentedViewController == nil && view.subviews.isEmpty else { return }
    let link = ProcessInfo.processInfo.environment["LAB_LINK"] ?? "http://localhost:8123/"
    if ProcessInfo.processInfo.environment["LAB_KIND"] == "plain" {
      let view = WKWebView(frame: self.view.bounds)
      self.view.addSubview(view)
      view.load(URLRequest(url: URL(string: link)!))
    } else {
      present(SFSafariViewController(url: URL(string: link)!), animated: false)
    }
  }
}

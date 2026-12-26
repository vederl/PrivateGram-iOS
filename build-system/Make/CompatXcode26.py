"""Applies minimal compatibility guards when building with Xcode < 27 (iOS 26 SDK)."""

import os
import re
import subprocess
import sys


def get_xcode_major_version():
    out = subprocess.check_output(["xcodebuild", "-version"], text=True)
    m = re.search(r"Xcode\s+(\d+)", out)
    if not m:
        raise RuntimeError(f"Could not parse Xcode version from: {out!r}")
    return int(m.group(1)), out.strip().splitlines()[0]


def replace_exact(path, target, replacement):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if replacement in text and target not in text:
        print(f"Already patched: {path}")
        return
    if target not in text:
        raise RuntimeError(f"Expected block not found in {path}")
    text = text.replace(target, replacement)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Patched: {path}")


def patch_all(root_dir):
    replace_exact(
        os.path.join(root_dir, "submodules/Display/Source/ReservedArea.swift"),
        """func activeOcclusionFrames(in view: UIView) -> [CGRect] {
    #if targetEnvironment(macCatalyst)
    // Catalyst: UIView.reservedRegions(kind:) (iOS 27.1) is absent from the Catalyst SDK and a Mac has no status corner.
    return []
    #else
    if #available(iOS 27.1, *) {
        return view.reservedRegions(kind: .occlusion).filter(\\.isActive).map(\\.frame)
    }
    return []
    #endif
}""",
        """func activeOcclusionFrames(in view: UIView) -> [CGRect] {
    return []
}""",
    )

    replace_exact(
        os.path.join(root_dir, "submodules/Display/Source/WindowContent.swift"),
        """    fileprivate var activeDivision: CGRect? {
        #if targetEnvironment(macCatalyst)
        // Catalyst: UIView.reservedRegions(kind:) (iOS 27.1) is absent from the Catalyst SDK and a Mac has no fold.
        return nil
        #else
        if #available(iOS 27.1, *) {
            return self.eventView.reservedRegions(kind: .division).first(where: \\.isActive)?.frame
        }
        return nil
        #endif
    }""",
        """    fileprivate var activeDivision: CGRect? {
        return nil
    }""",
    )

    replace_exact(
        os.path.join(root_dir, "submodules/TelegramCallsUI/Sources/Screencast/ScreenCaptureKitScreencastSource.swift"),
        "#if canImport(ScreenCaptureKit)",
        "#if false",
    )

    sim_plan_path = os.path.join(root_dir, "submodules/DebugSettingsUI/Sources/SimPlanStatusCheck.swift")
    sim_plan_stub = """import Foundation
import UIKit
import Display
import ComponentFlow
import AccountContext
import AlertComponent

func presentSimPlanStatusCheck(context: AccountContext, present: @escaping (ViewController) -> Void) {
    present(AlertScreen(context: context, content: [
        AnyComponentWithIdentity(id: "title", component: AnyComponent(AlertTitleComponent(title: "SIM Plan Check"))),
        AnyComponentWithIdentity(id: "text", component: AnyComponent(AlertTextComponent(content: .plain("Needs iOS 27 or later. This iPhone runs iOS \\(UIDevice.current.systemVersion)."))))
    ], actions: [.init(title: "OK", type: .default)]))
}
"""
    with open(sim_plan_path, "w", encoding="utf-8") as f:
        f.write(sim_plan_stub)
    print(f"Patched: {sim_plan_path}")


def main():
    root_dir = os.getcwd()
    if "--force" in sys.argv:
        patch_all(root_dir)
        return
    major, label = get_xcode_major_version()
    if major >= 27:
        print(f"{label} >= 27; no iOS 26 SDK compat patches needed.")
        return
    print(f"{label} < 27; applying iOS 26 SDK compat patches...")
    patch_all(root_dir)


if __name__ == "__main__":
    main()

import Flutter
import PhotosUI
import UIKit
import UniformTypeIdentifiers

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate, UIDocumentPickerDelegate, PHPickerViewControllerDelegate {
  private var pickerResult: FlutterResult?

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    if let controller = window?.rootViewController as? FlutterViewController {
      let permissionChannel = FlutterMethodChannel(
        name: "voicevault/mobile_permissions",
        binaryMessenger: controller.binaryMessenger
      )
      permissionChannel.setMethodCallHandler { [weak self] call, result in
        self?.handlePermissionCall(call: call, result: result)
      }

      let pickerChannel = FlutterMethodChannel(
        name: "voicevault/mobile_picker",
        binaryMessenger: controller.binaryMessenger
      )
      pickerChannel.setMethodCallHandler { [weak self] call, result in
        self?.handlePickerCall(call: call, result: result, presenter: controller)
      }
    }

    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
  }

  private func handlePermissionCall(call: FlutterMethodCall, result: @escaping FlutterResult) {
    switch call.method {
    case "requestPermission":
      // The app uses user-approved system pickers, so broad media-library
      // permission is not required for the first import flow.
      result("granted")
    default:
      result(FlutterMethodNotImplemented)
    }
  }

  private func handlePickerCall(
    call: FlutterMethodCall,
    result: @escaping FlutterResult,
    presenter: UIViewController
  ) {
    if pickerResult != nil {
      result(
        FlutterError(
          code: "picker_busy",
          message: "Another picker request is already active.",
          details: nil
        )
      )
      return
    }

    pickerResult = result

    switch call.method {
    case "pickVideo":
      var configuration = PHPickerConfiguration(photoLibrary: .shared())
      configuration.filter = .videos
      configuration.selectionLimit = 1

      let picker = PHPickerViewController(configuration: configuration)
      picker.delegate = self
      presenter.present(picker, animated: true)

    case "pickAudio":
      let picker = UIDocumentPickerViewController(
        forOpeningContentTypes: [UTType.audio],
        asCopy: true
      )
      picker.delegate = self
      presenter.present(picker, animated: true)

    default:
      pickerResult = nil
      result(FlutterMethodNotImplemented)
    }
  }

  func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
    picker.dismiss(animated: true)

    guard let flutterResult = pickerResult else { return }
    pickerResult = nil

    guard let item = results.first else {
      flutterResult(nil)
      return
    }

    let provider = item.itemProvider
    let videoType = UTType.movie.identifier

    if provider.hasItemConformingToTypeIdentifier(videoType) {
      provider.loadFileRepresentation(forTypeIdentifier: videoType) { url, error in
        if let error {
          flutterResult(
            FlutterError(code: "picker_error", message: error.localizedDescription, details: nil)
          )
          return
        }

        guard let url else {
          flutterResult(
            FlutterError(code: "picker_error", message: "Selected video is unavailable.", details: nil)
          )
          return
        }

        do {
          let data = try Data(contentsOf: url)
          let payload: [String: Any] = [
            "filename": url.lastPathComponent,
            "bytes": FlutterStandardTypedData(bytes: data),
            "mediaType": "video",
            "source": "gallery"
          ]
          flutterResult(payload)
        } catch {
          flutterResult(
            FlutterError(code: "picker_error", message: error.localizedDescription, details: nil)
          )
        }
      }
    } else {
      flutterResult(
        FlutterError(code: "picker_error", message: "Selected item is not a supported video.", details: nil)
      )
    }
  }

  func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
    guard let flutterResult = pickerResult else { return }
    pickerResult = nil

    guard let url = urls.first else {
      flutterResult(nil)
      return
    }

    do {
      let access = url.startAccessingSecurityScopedResource()
      defer {
        if access {
          url.stopAccessingSecurityScopedResource()
        }
      }

      let data = try Data(contentsOf: url)
      let payload: [String: Any] = [
        "filename": url.lastPathComponent,
        "bytes": FlutterStandardTypedData(bytes: data),
        "mediaType": "audio",
        "source": "files"
      ]
      flutterResult(payload)
    } catch {
      flutterResult(
        FlutterError(code: "picker_error", message: error.localizedDescription, details: nil)
      )
    }
  }

  func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
    pickerResult?(nil)
    pickerResult = nil
  }
}

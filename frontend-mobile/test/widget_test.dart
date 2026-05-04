import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend_mobile/main.dart';

void main() {
  testWidgets('renders vault setup and import sections', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(
      VoiceVaultApp(
        api: FakeMobileApi(),
        permissions: const FakePermissionGateway(),
        mediaPicker: FakeMediaPicker(),
      ),
    );

    expect(find.text('VoiceVault Mobile'), findsOneWidget);
    expect(find.text('Set up the local vault'), findsOneWidget);
    expect(find.text('Check backend'), findsOneWidget);
    expect(find.text('Create vault'), findsOneWidget);
    expect(find.text('Import media'), findsOneWidget);
  });

  testWidgets('checks backend, creates vault, and uploads audio', (
    WidgetTester tester,
  ) async {
    final api = FakeMobileApi();

    await tester.pumpWidget(
      VoiceVaultApp(
        api: api,
        permissions: const FakePermissionGateway(),
        mediaPicker: FakeMediaPicker(
          audio: PickedVaultMedia(
            filename: 'meeting.m4a',
            bytes: Uint8List.fromList([1, 2, 3]),
            mediaType: MediaType.audio,
            source: 'files',
          ),
        ),
      ),
    );

    await tester.tap(find.text('Check backend'));
    await tester.pumpAndSettle();
    expect(find.text('VoiceVault Mobile API is running.'), findsOneWidget);

    await tester.enterText(find.byType(TextField), 'Office iPhone');
    await tester.ensureVisible(find.text('Create vault'));
    await tester.tap(find.text('Create vault'));
    await tester.pumpAndSettle();

    expect(find.text('Vault ready for Office iPhone.'), findsOneWidget);
    expect(find.textContaining('Vault ID: vault-123'), findsOneWidget);

    await tester.ensureVisible(find.text('Import audio'));
    await tester.tap(find.text('Import audio'));
    await tester.pumpAndSettle();

    expect(find.text('Uploaded meeting.m4a successfully.'), findsOneWidget);
    expect(find.textContaining('meeting.m4a'), findsWidgets);
    expect(api.lastUploadedMediaName, 'meeting.m4a');
    expect(api.lastUploadedVaultId, 'vault-123');
  });

  testWidgets('denied permission blocks media upload', (
    WidgetTester tester,
  ) async {
    final api = FakeMobileApi();

    await tester.pumpWidget(
      VoiceVaultApp(
        api: api,
        permissions: const FakePermissionGateway(
          deniedTypes: {PermissionType.videoLibrary},
        ),
        mediaPicker: FakeMediaPicker(
          video: PickedVaultMedia(
            filename: 'demo.mp4',
            bytes: Uint8List.fromList([4, 5, 6]),
            mediaType: MediaType.video,
            source: 'gallery',
          ),
        ),
      ),
    );

    await tester.enterText(find.byType(TextField), 'Office iPhone');
    await tester.ensureVisible(find.text('Create vault'));
    await tester.tap(find.text('Create vault'));
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.text('Import video'));
    await tester.tap(find.text('Import video'));
    await tester.pumpAndSettle();

    expect(
      find.textContaining('video library permission was denied.'),
      findsOneWidget,
    );
    expect(api.lastUploadedMediaName, isNull);
  });
}

class FakeMobileApi implements MobileApi {
  String? lastUploadedVaultId;
  String? lastUploadedMediaName;

  @override
  Future<String> checkHealth() async {
    return 'VoiceVault Mobile API is running.';
  }

  @override
  Future<VaultRecord> createVault({
    required String deviceName,
    required String platform,
  }) async {
    return const VaultRecord(vaultId: 'vault-123');
  }

  @override
  Future<UploadResult> uploadMedia({
    required String vaultId,
    required PickedVaultMedia media,
  }) async {
    lastUploadedVaultId = vaultId;
    lastUploadedMediaName = media.filename;
    return const UploadResult(mediaId: 'media-456', vaultId: 'vault-123');
  }
}

class FakeMediaPicker implements MediaPicker {
  FakeMediaPicker({this.audio, this.video});

  final PickedVaultMedia? audio;
  final PickedVaultMedia? video;

  @override
  Future<PickedVaultMedia?> pickAudio() async => audio;

  @override
  Future<PickedVaultMedia?> pickVideo() async => video;
}

class FakePermissionGateway implements PermissionGateway {
  const FakePermissionGateway({this.deniedTypes = const {}});

  final Set<PermissionType> deniedTypes;

  @override
  Future<PermissionStatus> request(PermissionType permissionType) async {
    if (deniedTypes.contains(permissionType)) {
      return PermissionStatus.denied;
    }
    return PermissionStatus.granted;
  }
}

import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:http/http.dart' as http;

void main() {
  runApp(
    VoiceVaultApp(
      api: HttpMobileApi(baseUri: _defaultApiBaseUri()),
      permissions: const MethodChannelPermissionGateway(),
      mediaPicker: const MethodChannelMediaPicker(),
    ),
  );
}

Uri _defaultApiBaseUri() {
  if (kIsWeb) {
    return Uri.parse('http://127.0.0.1:5001/api/mobile');
  }

  return switch (defaultTargetPlatform) {
    TargetPlatform.android => Uri.parse('http://10.0.2.2:5001/api/mobile'),
    _ => Uri.parse('http://127.0.0.1:5001/api/mobile'),
  };
}

class VoiceVaultApp extends StatelessWidget {
  const VoiceVaultApp({
    super.key,
    required this.api,
    required this.permissions,
    required this.mediaPicker,
  });

  final MobileApi api;
  final PermissionGateway permissions;
  final MediaPicker mediaPicker;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'VoiceVault Mobile',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF0B5D5B),
          brightness: Brightness.light,
        ),
        scaffoldBackgroundColor: const Color(0xFFF6F4EE),
      ),
      home: VaultSetupScreen(
        api: api,
        permissions: permissions,
        mediaPicker: mediaPicker,
      ),
    );
  }
}

class VaultSetupScreen extends StatefulWidget {
  const VaultSetupScreen({
    super.key,
    required this.api,
    required this.permissions,
    required this.mediaPicker,
  });

  final MobileApi api;
  final PermissionGateway permissions;
  final MediaPicker mediaPicker;

  @override
  State<VaultSetupScreen> createState() => _VaultSetupScreenState();
}

class _VaultSetupScreenState extends State<VaultSetupScreen> {
  final TextEditingController _deviceNameController = TextEditingController(
    text: 'My Phone',
  );
  String _selectedPlatform = 'ios';
  bool _isCheckingHealth = false;
  bool _isCreatingVault = false;
  bool _isImporting = false;
  String _healthMessage = 'Backend not checked yet.';
  String _vaultMessage = 'No vault created yet.';
  String _permissionMessage = 'Permissions not requested yet.';
  String _importMessage = 'Create a vault before importing media.';
  String? _vaultId;
  final List<UploadRecord> _uploads = [];

  @override
  void dispose() {
    _deviceNameController.dispose();
    super.dispose();
  }

  Future<void> _checkBackendHealth() async {
    setState(() {
      _isCheckingHealth = true;
      _healthMessage = 'Checking backend...';
    });

    try {
      final status = await widget.api.checkHealth();
      if (!mounted) {
        return;
      }
      setState(() {
        _healthMessage = status;
      });
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _healthMessage = 'Backend check failed: $error';
      });
    } finally {
      if (mounted) {
        setState(() {
          _isCheckingHealth = false;
        });
      }
    }
  }

  Future<void> _createVault() async {
    final deviceName = _deviceNameController.text.trim();
    if (deviceName.isEmpty) {
      setState(() {
        _vaultMessage = 'Device name is required.';
      });
      return;
    }

    setState(() {
      _isCreatingVault = true;
      _vaultMessage = 'Creating vault...';
    });

    try {
      final vault = await widget.api.createVault(
        deviceName: deviceName,
        platform: _selectedPlatform,
      );
      if (!mounted) {
        return;
      }
      setState(() {
        _vaultId = vault.vaultId;
        _vaultMessage = 'Vault ready for $deviceName.';
        _importMessage =
            'Vault is ready. Import your first video or audio file.';
      });
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _vaultMessage = 'Vault creation failed: $error';
      });
    } finally {
      if (mounted) {
        setState(() {
          _isCreatingVault = false;
        });
      }
    }
  }

  Future<void> _importAudio() async {
    await _requestPermissionAndUpload(
      permissionType: PermissionType.audioLibrary,
      pickMedia: widget.mediaPicker.pickAudio,
    );
  }

  Future<void> _importVideo() async {
    await _requestPermissionAndUpload(
      permissionType: PermissionType.videoLibrary,
      pickMedia: widget.mediaPicker.pickVideo,
    );
  }

  Future<void> _requestPermissionAndUpload({
    required PermissionType permissionType,
    required Future<PickedVaultMedia?> Function() pickMedia,
  }) async {
    setState(() {
      _permissionMessage = 'Requesting ${permissionType.label} permission...';
    });

    try {
      final status = await widget.permissions.request(permissionType);
      if (!mounted) {
        return;
      }

      if (status == PermissionStatus.denied) {
        setState(() {
          _permissionMessage = '${permissionType.label} permission was denied.';
        });
        return;
      }

      setState(() {
        _permissionMessage = '${permissionType.label} permission granted.';
      });
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _permissionMessage = 'Permission request failed: $error';
      });
      return;
    }

    await _pickAndUpload(pickMedia);
  }

  Future<void> _pickAndUpload(
    Future<PickedVaultMedia?> Function() pickMedia,
  ) async {
    final vaultId = _vaultId;
    if (vaultId == null) {
      setState(() {
        _importMessage = 'Create a vault before importing media.';
      });
      return;
    }

    setState(() {
      _isImporting = true;
      _importMessage = 'Selecting media...';
    });

    try {
      final media = await pickMedia();
      if (media == null) {
        if (!mounted) {
          return;
        }
        setState(() {
          _importMessage = 'Import cancelled.';
        });
        return;
      }

      if (!mounted) {
        return;
      }
      setState(() {
        _importMessage = 'Uploading ${media.filename}...';
      });

      final upload = await widget.api.uploadMedia(
        vaultId: vaultId,
        media: media,
      );

      if (!mounted) {
        return;
      }
      setState(() {
        _uploads.insert(
          0,
          UploadRecord(
            mediaId: upload.mediaId,
            filename: media.filename,
            mediaType: media.mediaType,
          ),
        );
        _importMessage = 'Uploaded ${media.filename} successfully.';
      });
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        _importMessage = 'Import failed: $error';
      });
    } finally {
      if (mounted) {
        setState(() {
          _isImporting = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('VoiceVault Mobile'),
        backgroundColor: const Color(0xFFE2E8D5),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Set up the local vault',
                style: theme.textTheme.headlineMedium?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                'This screen checks the backend, creates the local vault id, and uploads selected video or audio into the backend pipeline.',
                style: theme.textTheme.bodyLarge,
              ),
              const SizedBox(height: 24),
              _StatusCard(
                title: 'Backend status',
                message: _healthMessage,
                accentColor: const Color(0xFF1D6F6A),
                action: FilledButton(
                  onPressed: _isCheckingHealth ? null : _checkBackendHealth,
                  child: Text(
                    _isCheckingHealth ? 'Checking...' : 'Check backend',
                  ),
                ),
              ),
              const SizedBox(height: 16),
              _StatusCard(
                title: 'Vault setup',
                message: _vaultMessage,
                accentColor: const Color(0xFF8B5E3C),
                footer: _vaultId == null
                    ? null
                    : SelectableText(
                        'Vault ID: $_vaultId',
                        style: theme.textTheme.bodyMedium?.copyWith(
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                action: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    TextField(
                      controller: _deviceNameController,
                      decoration: const InputDecoration(
                        labelText: 'Device name',
                        border: OutlineInputBorder(),
                      ),
                    ),
                    const SizedBox(height: 12),
                    SegmentedButton<String>(
                      segments: const [
                        ButtonSegment<String>(
                          value: 'ios',
                          label: Text('iPhone'),
                        ),
                        ButtonSegment<String>(
                          value: 'android',
                          label: Text('Android'),
                        ),
                      ],
                      selected: {_selectedPlatform},
                      onSelectionChanged: (selection) {
                        setState(() {
                          _selectedPlatform = selection.first;
                        });
                      },
                    ),
                    const SizedBox(height: 12),
                    FilledButton(
                      onPressed: _isCreatingVault ? null : _createVault,
                      child: Text(
                        _isCreatingVault ? 'Creating...' : 'Create vault',
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              _StatusCard(
                title: 'Import media',
                message: _importMessage,
                accentColor: const Color(0xFF394B7A),
                footer: _uploads.isEmpty
                    ? Text(
                        'Permission status: $_permissionMessage\n\nNo uploads yet.',
                      )
                    : Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('Permission status: $_permissionMessage'),
                          const SizedBox(height: 12),
                          ..._uploads.map(
                            (upload) => Padding(
                              padding: const EdgeInsets.only(bottom: 8),
                              child: Text(
                                '${upload.filename} - ${upload.mediaType.label} - ${upload.mediaId}',
                              ),
                            ),
                          ),
                        ],
                      ),
                action: Wrap(
                  spacing: 12,
                  runSpacing: 12,
                  children: [
                    FilledButton.icon(
                      onPressed: _isImporting || _vaultId == null
                          ? null
                          : _importVideo,
                      icon: const Icon(Icons.video_library_outlined),
                      label: Text(_isImporting ? 'Working...' : 'Import video'),
                    ),
                    FilledButton.tonalIcon(
                      onPressed: _isImporting || _vaultId == null
                          ? null
                          : _importAudio,
                      icon: const Icon(Icons.graphic_eq),
                      label: const Text('Import audio'),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _StatusCard extends StatelessWidget {
  const _StatusCard({
    required this.title,
    required this.message,
    required this.accentColor,
    required this.action,
    this.footer,
  });

  final String title;
  final String message;
  final Color accentColor;
  final Widget action;
  final Widget? footer;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: accentColor.withValues(alpha: 0.18)),
        boxShadow: [
          BoxShadow(
            color: accentColor.withValues(alpha: 0.08),
            blurRadius: 20,
            offset: const Offset(0, 10),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: Theme.of(
              context,
            ).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          Text(message),
          const SizedBox(height: 16),
          action,
          if (footer != null) ...[const SizedBox(height: 16), footer!],
        ],
      ),
    );
  }
}

enum PermissionType {
  audioLibrary('audio library'),
  videoLibrary('video library');

  const PermissionType(this.label);

  final String label;
}

enum PermissionStatus { granted, denied }

class VaultRecord {
  const VaultRecord({required this.vaultId});

  final String vaultId;
}

class UploadRecord {
  const UploadRecord({
    required this.mediaId,
    required this.filename,
    required this.mediaType,
  });

  final String mediaId;
  final String filename;
  final MediaType mediaType;
}

enum MediaType {
  audio('audio'),
  video('video');

  const MediaType(this.label);

  final String label;
}

class PickedVaultMedia {
  const PickedVaultMedia({
    required this.filename,
    required this.bytes,
    required this.mediaType,
    required this.source,
  });

  final String filename;
  final Uint8List bytes;
  final MediaType mediaType;
  final String source;
}

class UploadResult {
  const UploadResult({required this.mediaId, required this.vaultId});

  final String mediaId;
  final String vaultId;
}

abstract class MediaPicker {
  Future<PickedVaultMedia?> pickAudio();

  Future<PickedVaultMedia?> pickVideo();
}

abstract class PermissionGateway {
  Future<PermissionStatus> request(PermissionType permissionType);
}

class UnsupportedPermissionGateway implements PermissionGateway {
  const UnsupportedPermissionGateway();

  @override
  Future<PermissionStatus> request(PermissionType permissionType) async {
    return PermissionStatus.granted;
  }
}

class MethodChannelPermissionGateway implements PermissionGateway {
  const MethodChannelPermissionGateway();

  static const MethodChannel _channel = MethodChannel(
    'voicevault/mobile_permissions',
  );

  @override
  Future<PermissionStatus> request(PermissionType permissionType) async {
    final status = await _channel.invokeMethod<String>('requestPermission', {
      'type': permissionType.name,
    });

    if (status == 'granted') {
      return PermissionStatus.granted;
    }
    return PermissionStatus.denied;
  }
}

class MethodChannelMediaPicker implements MediaPicker {
  const MethodChannelMediaPicker();

  static const MethodChannel _channel = MethodChannel(
    'voicevault/mobile_picker',
  );

  @override
  Future<PickedVaultMedia?> pickAudio() {
    return _pick('pickAudio');
  }

  @override
  Future<PickedVaultMedia?> pickVideo() {
    return _pick('pickVideo');
  }

  Future<PickedVaultMedia?> _pick(String method) async {
    final result = await _channel.invokeMethod<Map<Object?, Object?>>(method);
    if (result == null) {
      return null;
    }

    final filename = result['filename'] as String?;
    final bytes = result['bytes'];
    final mediaTypeValue = result['mediaType'] as String?;
    final source = result['source'] as String?;

    if (filename == null ||
        bytes is! Uint8List ||
        mediaTypeValue == null ||
        source == null) {
      throw UnsupportedError(
        'Native picker returned an invalid media payload.',
      );
    }

    final mediaType = switch (mediaTypeValue) {
      'audio' => MediaType.audio,
      'video' => MediaType.video,
      _ => throw UnsupportedError('Unsupported media type: $mediaTypeValue'),
    };

    return PickedVaultMedia(
      filename: filename,
      bytes: bytes,
      mediaType: mediaType,
      source: source,
    );
  }
}

abstract class MobileApi {
  Future<String> checkHealth();

  Future<VaultRecord> createVault({
    required String deviceName,
    required String platform,
  });

  Future<UploadResult> uploadMedia({
    required String vaultId,
    required PickedVaultMedia media,
  });
}

class HttpMobileApi implements MobileApi {
  HttpMobileApi({required this.baseUri, http.Client? client})
    : _client = client ?? http.Client();

  final Uri baseUri;
  final http.Client _client;

  @override
  Future<String> checkHealth() async {
    final response = await _client.get(baseUri.resolve('health'));
    final data = _decodeJson(response);
    if (response.statusCode != 200) {
      throw data['error'] ?? 'Backend health request failed';
    }

    return '${data['service']} is ${data['status']}.';
  }

  @override
  Future<VaultRecord> createVault({
    required String deviceName,
    required String platform,
  }) async {
    final response = await _client.post(
      baseUri.resolve('vaults'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'device_name': deviceName, 'platform': platform}),
    );
    final data = _decodeJson(response);
    if (response.statusCode != 201) {
      throw data['error'] ?? 'Vault creation failed';
    }

    return VaultRecord(vaultId: data['vault_id'] as String);
  }

  @override
  Future<UploadResult> uploadMedia({
    required String vaultId,
    required PickedVaultMedia media,
  }) async {
    final request =
        http.MultipartRequest('POST', baseUri.resolve('media/upload'))
          ..fields['vault_id'] = vaultId
          ..fields['media_type'] = media.mediaType.label
          ..fields['source'] = media.source
          ..files.add(
            http.MultipartFile.fromBytes(
              'file',
              media.bytes,
              filename: media.filename,
            ),
          );

    final streamed = await request.send();
    final response = await http.Response.fromStream(streamed);
    final data = _decodeJson(response);
    if (response.statusCode != 201) {
      throw data['error'] ?? 'Upload failed';
    }

    return UploadResult(
      mediaId: data['media_id'] as String,
      vaultId: data['vault_id'] as String,
    );
  }

  Map<String, dynamic> _decodeJson(http.Response response) {
    final body = response.body.trim();
    if (body.isEmpty) {
      return <String, dynamic>{};
    }

    return jsonDecode(body) as Map<String, dynamic>;
  }
}

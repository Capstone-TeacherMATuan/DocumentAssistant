import 'dart:convert';
import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:webview_flutter/webview_flutter.dart';
import 'package:webview_flutter_android/webview_flutter_android.dart';
import 'package:webview_flutter_wkwebview/webview_flutter_wkwebview.dart';

void main() => runApp(const C04App());

class C04App extends StatelessWidget {
  const C04App({super.key});

  @override
  Widget build(BuildContext context) => const MaterialApp(home: Client());
}

class Client extends StatefulWidget {
  const Client({super.key});

  @override
  State<Client> createState() => _ClientState();
}

class _ClientState extends State<Client> {
  final endpoint = TextEditingController(
    text: const String.fromEnvironment('C04_ENDPOINT'),
  );
  WebViewController? controller;
  String? error;

  @override
  void initState() {
    super.initState();
    if (kDebugMode &&
        const bool.fromEnvironment('C04_AUTOCONNECT') &&
        endpoint.text.isNotEmpty) {
      WidgetsBinding.instance.addPostFrameCallback((_) => connect());
    }
  }

  Future<void> connect() async {
    final url = Uri.tryParse(endpoint.text.trim());
    final localDebug =
        kDebugMode &&
        url?.scheme == 'http' &&
        (url?.host == 'localhost' || url?.host == '127.0.0.1');
    if (url == null ||
        (url.scheme != 'https' && !localDebug) ||
        url.host.isEmpty ||
        url.userInfo.isNotEmpty) {
      setState(() => error = 'Enter the HTTPS address of your C04 server.');
      return;
    }
    final parameters = Platform.isIOS
        ? WebKitWebViewControllerCreationParams(
            allowsInlineMediaPlayback: true,
            mediaTypesRequiringUserAction: {},
          )
        : const PlatformWebViewControllerCreationParams();
    final web = WebViewController.fromPlatformCreationParams(
      parameters,
      onPermissionRequest: (request) async {
        if (request.types.isEmpty ||
            request.types.any(
              (type) =>
                  type != WebViewPermissionResourceType.camera &&
                  type != WebViewPermissionResourceType.microphone,
            )) {
          await request.deny();
          return;
        }
        if (Platform.isAndroid) {
          final permissions = <Permission>[
            if (request.types.contains(WebViewPermissionResourceType.camera))
              Permission.camera,
            if (request.types.contains(
              WebViewPermissionResourceType.microphone,
            ))
              Permission.microphone,
          ];
          final statuses = await permissions.request();
          if (statuses.isEmpty ||
              statuses.values.any((status) => !status.isGranted)) {
            await request.deny();
            return;
          }
        }
        await request.grant();
      },
    );
    await web.setJavaScriptMode(JavaScriptMode.unrestricted);
    await web.setNavigationDelegate(
      NavigationDelegate(
        onNavigationRequest: (request) {
          final destination = Uri.tryParse(request.url);
          return destination != null &&
                  destination.scheme == url.scheme &&
                  destination.origin == url.origin
              ? NavigationDecision.navigate
              : NavigationDecision.prevent;
        },
      ),
    );
    await web.addJavaScriptChannel(
      'C04Save',
      onMessageReceived: (message) async {
        if (message.message.length > 7000000) return;
        try {
          final value = jsonDecode(message.message) as Map<String, dynamic>;
          final name = (value['name'] as String).replaceAll(
            RegExp(r'[^a-zA-Z0-9._-]'),
            '_',
          );
          final bytes = base64Decode(value['bytes'] as String);
          if (bytes.length <= 5242880) {
            await FilePicker.platform.saveFile(
              fileName: name.isEmpty || name == '.' || name == '..'
                  ? 'attachment'
                  : name,
              bytes: bytes,
            );
          }
        } catch (_) {
          if (mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(content: Text('Attachment could not be saved.')),
            );
          }
        }
      },
    );
    if (web.platform case final AndroidWebViewController android) {
      if (kDebugMode) await AndroidWebViewController.enableDebugging(true);
      await android.setMediaPlaybackRequiresUserGesture(false);
      await android.setOnShowFileSelector((settings) async {
        if (settings.isCaptureEnabled) {
          final image = await ImagePicker().pickImage(
            source: ImageSource.camera,
          );
          return image == null ? [] : [Uri.file(image.path).toString()];
        }
        final selected = await FilePicker.platform.pickFiles();
        return [
          for (final file in selected?.files ?? <PlatformFile>[])
            if (file.path != null) Uri.file(file.path!).toString(),
        ];
      });
    }
    await web.loadRequest(url);
    if (mounted) {
      setState(() {
        controller = web;
        error = null;
      });
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('DocumentAssistant C04'),
      actions: [
        if (controller != null)
          IconButton(
            tooltip: 'Change server',
            onPressed: () async {
              try {
                await controller?.runJavaScript(
                  "window.dispatchEvent(new Event('pagehide'))",
                );
              } finally {
                if (mounted) setState(() => controller = null);
              }
            },
            icon: const Icon(Icons.settings),
          ),
      ],
    ),
    body: SafeArea(
      child: controller == null
          ? Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                children: [
                  TextField(
                    controller: endpoint,
                    decoration: InputDecoration(
                      labelText: 'HTTPS server',
                      errorText: error,
                    ),
                    keyboardType: TextInputType.url,
                  ),
                  FilledButton(
                    onPressed: connect,
                    child: const Text('Open C04'),
                  ),
                ],
              ),
            )
          : WebViewWidget(controller: controller!),
    ),
  );

  @override
  void dispose() {
    endpoint.dispose();
    super.dispose();
  }
}

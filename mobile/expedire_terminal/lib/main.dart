import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'src/screens/inventory_screen.dart';
import 'src/screens/app_shell.dart';
import 'src/screens/operation_screen.dart';
import 'src/screens/scanner_screen.dart';
import 'src/screens/transport_detail_screen.dart';
import 'src/screens/login_screen.dart';
import 'src/theme/app_theme.dart';

void main() {
  runApp(const ProviderScope(child: ExpedireTerminalApp()));
}

class ExpedireTerminalApp extends StatelessWidget {
  const ExpedireTerminalApp({super.key});

  @override
  Widget build(BuildContext context) {
    final router = GoRouter(
      initialLocation: '/login',
      routes: [
        GoRoute(
          path: '/login',
          builder: (context, state) => const LoginScreen(),
        ),
        GoRoute(
          path: '/app',
          builder: (context, state) => const AppShell(),
        ),
        GoRoute(
          path: '/',
          redirect: (context, state) => '/app',
        ),
        GoRoute(
          path: '/transportes/:id',
          builder: (context, state) => TransportDetailScreen(
            transporteId: state.pathParameters['id'] ?? '',
          ),
        ),
        GoRoute(
          path: '/scanner',
          builder: (context, state) => ScannerScreen(
            transporteId: state.uri.queryParameters['transporteId'] ?? '',
          ),
        ),
        GoRoute(
          path: '/operacao/:codigo',
          builder: (context, state) => OperationScreen(
            codigoEtiqueta: state.pathParameters['codigo'] ?? '',
            transporteId: state.uri.queryParameters['transporteId'] ?? '',
          ),
        ),
        GoRoute(
          path: '/estoque',
          builder: (context, state) => const InventoryScreen(),
        ),
      ],
    );

    return MaterialApp.router(
      title: 'Expedire Mobile',
      theme: buildExpedireTheme(),
      routerConfig: router,
      debugShowCheckedModeBanner: false,
    );
  }
}

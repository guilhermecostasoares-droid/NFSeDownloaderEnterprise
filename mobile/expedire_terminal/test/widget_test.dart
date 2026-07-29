import 'package:expedire_terminal/main.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('mostra a tela inicial do terminal', (tester) async {
    await tester.pumpWidget(const ProviderScope(child: ExpedireTerminalApp()));
    await tester.pump(const Duration(milliseconds: 300));

    expect(find.text('Expedire Mobile'), findsOneWidget);
    expect(find.text('Login operacional'), findsOneWidget);
    expect(find.text('Entrar'), findsOneWidget);
  });
}

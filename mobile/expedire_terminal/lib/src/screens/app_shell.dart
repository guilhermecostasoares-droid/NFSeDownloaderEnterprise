import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../services/terminal_api.dart';
import 'agenda_screen.dart';
import 'checklists_screen.dart';
import 'equipment_screen.dart';
import 'home_screen.dart';
import 'inventory_screen.dart';

class AppShell extends ConsumerStatefulWidget {
  const AppShell({super.key});

  @override
  ConsumerState<AppShell> createState() => _AppShellState();
}

class _AppShellState extends ConsumerState<AppShell> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authUserProvider);
    const pages = [
      AgendaScreen(),
      HomeScreen(),
      InventoryScreen(),
      ChecklistsScreen(),
      EquipmentScreen(),
    ];
    return Scaffold(
      body: IndexedStack(index: _index, children: pages),
      drawer: NavigationDrawer(
        selectedIndex: _index,
        onDestinationSelected: (value) {
          Navigator.of(context).pop();
          setState(() => _index = value);
        },
        children: [
          DrawerHeader(
            decoration: const BoxDecoration(color: Color(0xFF155E75)),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Expedire Mobile',
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: 20,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const Spacer(),
                Text(
                  user?['name']?.toString() ?? 'Operador',
                  style: const TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.w800,
                    fontSize: 16,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  '${user?['company_id'] ?? 'tsgjml'} / ${user?['branch_id'] ?? 'tsgjml-matriz'}',
                  style: const TextStyle(
                      color: Color(0xFFDDECF1), fontWeight: FontWeight.w600),
                ),
              ],
            ),
          ),
          const NavigationDrawerDestination(
            icon: Icon(Icons.calendar_month_outlined),
            label: Text('Agenda'),
          ),
          const NavigationDrawerDestination(
            icon: Icon(Icons.local_shipping_outlined),
            label: Text('Transportes'),
          ),
          const NavigationDrawerDestination(
            icon: Icon(Icons.inventory_2_outlined),
            label: Text('Estoque'),
          ),
          const NavigationDrawerDestination(
            icon: Icon(Icons.fact_check_outlined),
            label: Text('Checklists'),
          ),
          const NavigationDrawerDestination(
            icon: Icon(Icons.precision_manufacturing_outlined),
            label: Text('Equipamentos'),
          ),
          Padding(
            padding: const EdgeInsets.all(12),
            child: OutlinedButton.icon(
              icon: const Icon(Icons.logout),
              label: const Text('Sair'),
              onPressed: () {
                ref.read(authTokenProvider.notifier).state = '';
                ref.read(authUserProvider.notifier).state = null;
                context.go('/login');
              },
            ),
          ),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (value) => setState(() => _index = value),
        destinations: const [
          NavigationDestination(
              icon: Icon(Icons.calendar_month_outlined), label: 'Agenda'),
          NavigationDestination(
              icon: Icon(Icons.local_shipping_outlined), label: 'Transp.'),
          NavigationDestination(
              icon: Icon(Icons.inventory_2_outlined), label: 'Estoque'),
          NavigationDestination(
              icon: Icon(Icons.fact_check_outlined), label: 'Checks'),
          NavigationDestination(
              icon: Icon(Icons.precision_manufacturing_outlined),
              label: 'Maq.'),
        ],
      ),
    );
  }
}

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/painel.dart';
import '../../../shared/providers.dart';
import '../../../shared/widgets/app_widgets.dart';

class SeletorLinha extends ConsumerWidget {
  const SeletorLinha({super.key, required this.painel});

  final Painel painel;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final String? atual = ref.watch(linhaSelecionadaProvider);
    final LinhaSelecionadaNotifier notifier =
        ref.read(linhaSelecionadaProvider.notifier);

    return Container(
      padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg, vertical: AppSpacing.sm),
      decoration: const BoxDecoration(
        color: AppColors.surface,
        border: Border(bottom: BorderSide(color: AppColors.border)),
      ),
      child: Wrap(
        spacing: AppSpacing.xs,
        runSpacing: AppSpacing.sm,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: <Widget>[
          const Padding(
            padding: EdgeInsets.only(right: AppSpacing.sm),
            child: Text('Linha', style: AppTextStyles.label),
          ),
          TagFiltro(
              texto: 'Todas',
              ativa: atual == null,
              onTap: () => notifier.selecionar(null)),
          for (final LinhaOnibus l in painel.linhas)
            TagFiltro(
              texto: '${l.codigo} · ${l.destino}',
              ativa: atual == l.codigo,
              onTap: () => notifier.selecionar(l.codigo),
            ),
        ],
      ),
    );
  }
}

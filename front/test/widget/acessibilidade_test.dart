import 'package:ferret/shared/dados_exemplo.dart';
import 'package:ferret/shared/widgets/app_widgets.dart';
import 'package:ferret/shared/widgets/charts.dart';
import 'package:ferret/shared/widgets/tabela_ordenavel.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';

Widget _tela(Widget filho) =>
    MaterialApp(home: Scaffold(body: SingleChildScrollView(child: filho)));

void main() {
  testWidgets('Campo de texto tem rótulo para o leitor de tela',
      (WidgetTester tester) async {
    final SemanticsHandle semantica = tester.ensureSemantics();
    await tester.pumpWidget(_tela(const AppTextField(
        label: 'E-mail institucional', hint: 'gestor@semob.gov.br')));

    final SemanticsNode campo = tester.getSemantics(find.byType(EditableText));
    expect(campo.label, startsWith('E-mail institucional'));
    expect(find.text('gestor@semob.gov.br'), findsOneWidget);
    semantica.dispose();
  });

  testWidgets('Gráfico pode ser lido como tabela', (WidgetTester tester) async {
    await tester.pumpWidget(_tela(const SizedBox(
      height: 320,
      child: GraficoLinha(
        nomeSerie: 'Passageiros',
        serie: <PontoSerie>[
          PontoSerie('01/08', 32100),
          PontoSerie('02/08', 30500),
          PontoSerie('03/08', 12800),
        ],
      ),
    )));

    await tester.tap(find.text('Ver como tabela'));
    await tester.pumpAndSettle();

    expect(find.text('Passageiros'), findsOneWidget);
    expect(find.text('30.500'), findsOneWidget);
    expect(find.text('Ver gráfico'), findsOneWidget);
  });

  testWidgets('Tabela longa é dividida em páginas',
      (WidgetTester tester) async {
    await tester.pumpWidget(_tela(TabelaOrdenavel<int>(
      itens: <int>[for (int i = 1; i <= 30; i++) i],
      porPagina: 25,
      colunas: <ColunaTabela<int>>[
        ColunaTabela<int>(titulo: 'Número', valor: (int n) => n),
      ],
    )));

    expect(find.text('1–25 de 30'), findsOneWidget);
    expect(find.text('30'), findsNothing);

    await tester.ensureVisible(find.byTooltip('Próxima página'));
    await tester.tap(find.byTooltip('Próxima página'));
    await tester.pumpAndSettle();

    expect(find.text('26–30 de 30'), findsOneWidget);
    expect(find.text('30'), findsOneWidget);
  });
}

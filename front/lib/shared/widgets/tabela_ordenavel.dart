import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';

class ColunaTabela<T> {
  const ColunaTabela({
    required this.titulo,
    required this.valor,
    this.texto,
    this.numerica = false,
  });

  final String titulo;

  final Comparable<dynamic> Function(T item) valor;

  final String Function(T item)? texto;
  final bool numerica;
}

class TabelaOrdenavel<T> extends StatefulWidget {
  const TabelaOrdenavel({
    super.key,
    required this.itens,
    required this.colunas,
    this.ordenarPor = 0,
    this.crescente = true,
    this.porPagina,
  });

  final List<T> itens;
  final List<ColunaTabela<T>> colunas;
  final int ordenarPor;
  final bool crescente;
  final int? porPagina;

  @override
  State<TabelaOrdenavel<T>> createState() => _TabelaOrdenavelState<T>();
}

class _TabelaOrdenavelState<T> extends State<TabelaOrdenavel<T>> {
  late int _coluna = widget.ordenarPor;
  late bool _crescente = widget.crescente;
  int _pagina = 0;

  @override
  void didUpdateWidget(TabelaOrdenavel<T> anterior) {
    super.didUpdateWidget(anterior);
    if (anterior.itens.length != widget.itens.length) _pagina = 0;
  }

  @override
  Widget build(BuildContext context) {
    final ColunaTabela<T> criterio = widget.colunas[_coluna];
    final List<T> ordenados = <T>[...widget.itens]..sort((T a, T b) {
        final int r = criterio.valor(a).compareTo(criterio.valor(b));
        return _crescente ? r : -r;
      });
    final int? tamanho = widget.porPagina;
    if (tamanho == null || ordenados.length <= tamanho) {
      return _tabela(ordenados);
    }
    final int paginas = (ordenados.length / tamanho).ceil();
    final int pagina = _pagina.clamp(0, paginas - 1);
    final int inicio = pagina * tamanho;
    final int fim = (inicio + tamanho).clamp(0, ordenados.length);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: <Widget>[
        _tabela(ordenados.sublist(inicio, fim)),
        const SizedBox(height: AppSpacing.sm),
        Row(
          mainAxisAlignment: MainAxisAlignment.end,
          children: <Widget>[
            Text(
              '${inicio + 1}–$fim de ${ordenados.length}',
              style: AppTextStyles.caption,
            ),
            const SizedBox(width: AppSpacing.sm),
            IconButton(
              tooltip: 'Página anterior',
              icon: const Icon(Icons.chevron_left),
              onPressed: pagina == 0
                  ? null
                  : () => setState(() => _pagina = pagina - 1),
            ),
            IconButton(
              tooltip: 'Próxima página',
              icon: const Icon(Icons.chevron_right),
              onPressed: pagina >= paginas - 1
                  ? null
                  : () => setState(() => _pagina = pagina + 1),
            ),
          ],
        ),
      ],
    );
  }

  Widget _tabela(List<T> ordenados) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: DataTable(
        sortColumnIndex: _coluna,
        sortAscending: _crescente,
        headingTextStyle:
            AppTextStyles.label.copyWith(color: AppColors.textSecondary),
        columns: <DataColumn>[
          for (int i = 0; i < widget.colunas.length; i++)
            DataColumn(
              label: Text(widget.colunas[i].titulo),
              numeric: widget.colunas[i].numerica,
              onSort: (int coluna, bool crescente) => setState(() {
                _coluna = coluna;
                _crescente = crescente;
                _pagina = 0;
              }),
            ),
        ],
        rows: <DataRow>[
          for (final T item in ordenados)
            DataRow(
              cells: <DataCell>[
                for (final ColunaTabela<T> c in widget.colunas)
                  DataCell(Text(
                    c.texto?.call(item) ?? '${c.valor(item)}',
                    style: c.numerica
                        ? AppTextStyles.body
                            .copyWith(fontFamily: AppTextStyles.mono)
                        : AppTextStyles.body,
                  )),
              ],
            ),
        ],
      ),
    );
  }
}

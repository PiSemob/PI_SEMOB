import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';

class AppCard extends StatelessWidget {
  const AppCard({super.key, required this.child, this.padding});

  final Widget child;
  final EdgeInsetsGeometry? padding;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: AppColors.surface,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AppSpacing.radius),
        side: const BorderSide(color: AppColors.border),
      ),
      child: Padding(
        padding: padding ?? const EdgeInsets.all(AppSpacing.lg - 4),
        child: child,
      ),
    );
  }
}

class AppButton extends StatelessWidget {
  const AppButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.icone,
    this.secundario = false,
    this.carregando = false,
    this.compacto = false,
  });

  final String label;
  final VoidCallback? onPressed;
  final IconData? icone;
  final bool secundario;
  final bool carregando;

  final bool compacto;

  @override
  Widget build(BuildContext context) {
    final Size? tamanho = compacto ? const Size(0, 38) : null;
    final EdgeInsets? recuo =
        compacto ? const EdgeInsets.symmetric(horizontal: 14) : null;
    final Widget conteudo = carregando
        ? const SizedBox(
            height: 20,
            width: 20,
            child: CircularProgressIndicator(strokeWidth: 2),
          )
        : Text(label);
    final Widget? icon = icone == null ? null : Icon(icone, size: 18);

    if (secundario) {
      return OutlinedButton.icon(
        style: OutlinedButton.styleFrom(minimumSize: tamanho, padding: recuo),
        onPressed: carregando ? null : onPressed,
        icon: icon,
        label: conteudo,
      );
    }
    return FilledButton.icon(
      style: FilledButton.styleFrom(minimumSize: tamanho, padding: recuo),
      onPressed: carregando ? null : onPressed,
      icon: icon,
      label: conteudo,
    );
  }
}

class AppTextField extends StatefulWidget {
  const AppTextField({
    super.key,
    required this.label,
    this.controller,
    this.hint,
    this.icone,
    this.obscure = false,
    this.keyboardType,
    this.validator,
    this.onSubmitted,
    this.onChanged,
    this.autofillHints,
    this.textInputAction,
  });

  final String label;
  final TextEditingController? controller;
  final String? hint;
  final IconData? icone;

  final bool obscure;
  final TextInputType? keyboardType;
  final String? Function(String?)? validator;
  final ValueChanged<String>? onSubmitted;
  final ValueChanged<String>? onChanged;
  final Iterable<String>? autofillHints;
  final TextInputAction? textInputAction;

  @override
  State<AppTextField> createState() => _AppTextFieldState();
}

class _AppTextFieldState extends State<AppTextField> {
  late bool _oculto = widget.obscure;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        ExcludeSemantics(
          child: Text(widget.label, style: AppTextStyles.label),
        ),
        const SizedBox(height: 6),
        Semantics(
          label: widget.label,
          child: TextFormField(
            controller: widget.controller,
            obscureText: _oculto,
            keyboardType: widget.keyboardType,
            validator: widget.validator,
            onFieldSubmitted: widget.onSubmitted,
            onChanged: widget.onChanged,
            autofillHints: widget.autofillHints,
            textInputAction: widget.textInputAction,
            decoration: InputDecoration(
              hintText: widget.hint,
              prefixIcon:
                  widget.icone == null ? null : Icon(widget.icone, size: 19),
              suffixIcon: widget.obscure
                  ? IconButton(
                      tooltip: _oculto ? 'Mostrar senha' : 'Ocultar senha',
                      icon: Icon(
                        _oculto
                            ? Icons.visibility_outlined
                            : Icons.visibility_off_outlined,
                        size: 19,
                        color: AppColors.textMuted,
                      ),
                      onPressed: () => setState(() => _oculto = !_oculto),
                    )
                  : null,
            ),
          ),
        ),
      ],
    );
  }
}

class AppSectionTitle extends StatelessWidget {
  const AppSectionTitle(this.titulo, {super.key, this.acao, this.subtitulo});

  final String titulo;
  final String? subtitulo;
  final Widget? acao;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.md),
      child: Row(
        children: <Widget>[
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(titulo, style: AppTextStyles.section),
                if (subtitulo != null) ...<Widget>[
                  const SizedBox(height: 2),
                  Text(subtitulo!, style: AppTextStyles.caption),
                ],
              ],
            ),
          ),
          if (acao != null) acao!,
        ],
      ),
    );
  }
}

class EmptyState extends StatelessWidget {
  const EmptyState({
    super.key,
    required this.mensagem,
    this.icone = Icons.inbox_outlined,
  });

  final String mensagem;
  final IconData icone;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            Icon(icone, size: 32, color: AppColors.textMuted),
            const SizedBox(height: 12),
            Text(
              mensagem,
              textAlign: TextAlign.center,
              style: AppTextStyles.caption,
            ),
          ],
        ),
      ),
    );
  }
}

class AreaClicavel extends StatefulWidget {
  const AreaClicavel({
    super.key,
    required this.child,
    required this.onTap,
    this.raio = AppSpacing.radiusSm,
    this.hoverColor,
    this.rotulo,
    this.selecionado,
  });

  final Widget child;
  final VoidCallback? onTap;
  final double raio;
  final Color? hoverColor;
  final String? rotulo;
  final bool? selecionado;

  @override
  State<AreaClicavel> createState() => _AreaClicavelState();
}

class _AreaClicavelState extends State<AreaClicavel> {
  bool _foco = false;

  @override
  Widget build(BuildContext context) {
    final BorderRadius raio = BorderRadius.circular(widget.raio);
    return Semantics(
      button: true,
      selected: widget.selecionado,
      label: widget.rotulo,
      child: InkWell(
        onTap: widget.onTap,
        borderRadius: raio,
        hoverColor: widget.hoverColor,
        onFocusChange: (bool foco) => setState(() => _foco = foco),
        child: DecoratedBox(
          position: DecorationPosition.foreground,
          decoration: BoxDecoration(
            borderRadius: raio,
            border:
                _foco ? Border.all(color: AppColors.primary, width: 2) : null,
          ),
          child: widget.child,
        ),
      ),
    );
  }
}

class TagFiltro extends StatelessWidget {
  const TagFiltro({
    super.key,
    required this.texto,
    required this.ativa,
    required this.onTap,
  });

  final String texto;
  final bool ativa;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final BorderRadius raio = BorderRadius.circular(AppSpacing.radiusSm);
    return Padding(
      padding: const EdgeInsets.only(right: AppSpacing.xs),
      child: Material(
        color: ativa ? AppColors.primarySoft : AppColors.surface,
        shape: RoundedRectangleBorder(
          borderRadius: raio,
          side: BorderSide(
            color: ativa ? AppColors.primary : AppColors.border,
          ),
        ),
        child: AreaClicavel(
          onTap: onTap,
          selecionado: ativa,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
            child: Text(
              texto,
              style: AppTextStyles.caption.copyWith(
                fontWeight: ativa ? FontWeight.w600 : FontWeight.w500,
                color: ativa ? AppColors.primary : AppColors.textSecondary,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class AvisoNoCartao extends StatelessWidget {
  const AvisoNoCartao({super.key, required this.texto});

  final String texto;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.sm + 4, vertical: AppSpacing.sm),
      decoration: BoxDecoration(
        color: AppColors.primarySoft,
        borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
      ),
      child: Row(
        children: <Widget>[
          const Icon(Icons.info_outline, size: 16, color: AppColors.primary),
          const SizedBox(width: AppSpacing.sm),
          Expanded(
            child: Text(
              texto,
              style:
                  AppTextStyles.caption.copyWith(color: AppColors.textPrimary),
            ),
          ),
        ],
      ),
    );
  }
}

class AppLogos {
  const AppLogos._();

  static const String ferret = 'assets/logos/ferret.png';
  static const String ferretJr = 'assets/logos/ferret_jr.jpg';
}

class AppLogo extends StatelessWidget {
  const AppLogo({super.key, this.compacto = false});

  final bool compacto;

  @override
  Widget build(BuildContext context) {
    final double lado = compacto ? 32 : 34;

    final Widget marca = SizedBox(
      height: lado,
      width: lado,
      child: Image.asset(
        AppLogos.ferret,
        fit: BoxFit.contain,
        errorBuilder: (BuildContext _, Object __, StackTrace? ___) => Container(
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: AppColors.primary,
            borderRadius: BorderRadius.circular(AppSpacing.radiusSm),
          ),
          child: const Text(
            'F',
            style: TextStyle(
              fontSize: 17,
              fontWeight: FontWeight.w700,
              color: Colors.white,
            ),
          ),
        ),
      ),
    );

    if (compacto) return marca;

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: <Widget>[
        marca,
        const SizedBox(width: 10),
        const Flexible(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: <Widget>[
              Text(
                'Ferret',
                style: TextStyle(
                  fontSize: 17,
                  fontWeight: FontWeight.w700,
                  height: 1.1,
                  color: AppColors.textPrimary,
                ),
              ),
              Text(
                'Inteligência de mobilidade',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: AppTextStyles.caption,
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class FundoMarca extends StatelessWidget {
  const FundoMarca({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return DecoratedBox(
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: <Color>[AppColors.brandTop, AppColors.fundoLogin],
        ),
      ),
      child: child,
    );
  }
}

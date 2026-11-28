import 'package:ferret/shared/formatters.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('Números compactos saem em português', () {
    expect(fmtCompacto(1500000), '1,5 mi');
    expect(fmtCompacto(2300), '2 mil');
    expect(fmtCompacto(850), '850');
  });
}

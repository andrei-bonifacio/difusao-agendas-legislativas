from datetime import date, datetime
import unittest

from legis.datas import data_hora_local, mes_local


class TestDatas(unittest.TestCase):
    def test_iso_sem_fuso_usa_horario_local(self):
        valor = data_hora_local("2025-03-01T00:00:00")
        self.assertEqual(valor.isoformat(), "2025-03-01T00:00:00-03:00")
        self.assertEqual(valor.month, 3)
        self.assertEqual(mes_local("2025-03-01T00:00:00"), date(2025, 3, 1))

    def test_data_brasileira(self):
        self.assertEqual(mes_local("01/03/2025"), date(2025, 3, 1))
        self.assertEqual(mes_local("01/03/2025 14:30"), date(2025, 3, 1))
        self.assertEqual(
            data_hora_local("01/03/2025 14:30:15").isoformat(),
            "2025-03-01T14:30:15-03:00",
        )

    def test_data_basica_aaaammdd(self):
        self.assertEqual(mes_local("20250301"), date(2025, 3, 1))

    def test_utc_com_fuso_converte_para_local(self):
        valor = data_hora_local("2025-03-01T02:00:00Z")
        self.assertEqual(valor.isoformat(), "2025-02-28T23:00:00-03:00")
        self.assertEqual(mes_local("2025-03-01T02:00:00Z"), date(2025, 2, 1))

    def test_datetime_e_date_como_entrada(self):
        self.assertEqual(
            data_hora_local(datetime(2025, 3, 1, 10, 0)).isoformat(),
            "2025-03-01T10:00:00-03:00",
        )
        self.assertEqual(mes_local(date(2025, 3, 1)), date(2025, 3, 1))

    def test_valores_invalidos_retornam_none(self):
        for valor in (None, "", "   ", "31/02/2025", "texto qualquer", 20250301):
            with self.subTest(valor=valor):
                self.assertIsNone(data_hora_local(valor))
                self.assertIsNone(mes_local(valor))


if __name__ == "__main__":
    unittest.main()

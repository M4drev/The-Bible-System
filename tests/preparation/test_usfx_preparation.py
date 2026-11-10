import unittest
from xml.etree import ElementTree as XML

from tools.prepare_initial_bibles import book_records


def prepare(body):
    return book_records(XML.fromstring(f'<book id="EXM">{body}</book>'),
                        {'title': 'Fixture sintética', 'abbreviation': 'Exm'}, 1)


class UsfxPreparationTest(unittest.TestCase):
    def test_combined_label_and_note_do_not_change_body(self):
        rows = prepare('<c id="1"/><p><v id="3-4" bcv="EXM.1.3"/>'
                       'Amostra <add>artificial</add><f><ft>Nota separada.</ft></f>.'
                       '<ve/></p>')
        verse = next(row for row in rows if row['type'] == 'verse')
        note = next(row for row in rows if row['type'] == 'note')
        self.assertEqual(verse['label'], '3-4')
        self.assertEqual(verse['text'], 'Amostra artificial.')
        self.assertEqual(note['text'], 'Nota separada.')
        self.assertEqual(note['verse_ordinal'], 1)

    def test_verse_continues_across_poetry_and_keeps_unicode(self):
        rows = prepare('<c id="1"/><q><v id="3a" bcv="EXM.1.3a"/>'
                       'Linha á 🙂</q><q>linha בּ<ve/></q>')
        self.assertEqual(next(row['text'] for row in rows if row['type'] == 'verse'),
                         'Linha á 🙂\nlinha בּ')

    def test_note_only_preserves_label_without_inventing_body(self):
        rows = prepare('<c id="1"/><p><v id="5" bcv="EXM.1.5"/>'
                       '<f><ft>Omitido na fonte sintética.</ft></f><ve/></p>')
        self.assertIsNone(next(row['text'] for row in rows if row['type'] == 'verse'))

    def test_blank_without_note_fails(self):
        with self.assertRaisesRegex(ValueError, 'vazio sem nota'):
            prepare('<c id="1"/><p><v id="1" bcv="EXM.1.1"/><ve/></p>')

    def test_duplicate_label_fails(self):
        with self.assertRaisesRegex(ValueError, 'duplicado'):
            prepare('<c id="1"/><p><v id="1" bcv="EXM.1.1"/>Texto A<ve/>'
                    '<v id="1" bcv="EXM.1.1"/>Texto B<ve/></p>')

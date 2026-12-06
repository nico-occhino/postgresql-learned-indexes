import unittest
from native.dli.experiments.task43_relation_inventory import inventory


class Cursor:
    def __init__(self,row): self.row=row
    def fetchone(self): return self.row


class Database:
    def execute(self,stmt,params):
        if 'pg_table_size' in stmt: return Cursor((200,))
        return Cursor({'heap':(1,'r',160,230),'idx':(2,'i',25,30),
                       'cli_research.generations':(3,'r',10,15)}[params[0]])


class InventoryTests(unittest.TestCase):
    def test_cli_side_state_separate_from_heap(self):
        result=inventory(Database(),'C-CLI','heap',['idx'],dedicated_database=True)
        self.assertEqual(result['index_and_side_bytes'],45)
        self.assertEqual(result['heap']['table_bytes_excluding_indexes'],200)
        self.assertEqual(len(result['side_relations']),1)

    def test_selector_ownership_and_wrong_relations_rejected(self):
        with self.assertRaises(ValueError): inventory(Database(),'CLI','heap',['idx'])
        with self.assertRaises(ValueError): inventory(Database(),'E1','heap',['idx','idx'])
        with self.assertRaises(ValueError): inventory(Database(),'HNSW','idx',['heap'])

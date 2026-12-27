import pytest
from configio.parser import parse_rows
from configio.loader import load_config
from configio.writer import dump_config

def test_complex_records():
    text = '\ufeff# comment\r\nkey,value\r\n\r\n a ,"one\r\n# two, ""three"""\r\nb,\nc,""\nd, x '
    assert load_config(text) == {"a": 'one\r\n# two, "three"', "b": "", "c": "", "d": " x "}

def test_empty_fields():
    assert parse_rows('"",\n,\n') == [["", ""], ["", ""]]

@pytest.mark.parametrize("text", [
    "", "# only comment\n", "name,value\n", "key,value\na\n",
    "key,value\na,1,2\n", "key,value\na,1\n a ,2\n",
    "key,value\n ,1\n", 'key,value\na,"oops', 'key,value\na,"ok"x',
    'key,value\na,o"k'
])
def test_invalid(text):
    with pytest.raises(ValueError):
        load_config(text)

def test_round_trip():
    data = {"#tag": "", "quote": '"', "multi": "a\nb", "comma": ",", "space": "  "}
    output = dump_config(data)
    assert "\r" not in output
    assert load_config(output) == data

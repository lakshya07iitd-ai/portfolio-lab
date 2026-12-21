"""Bhavcopy parsing: both NSE formats, ETF filtering, schema drift."""

import pytest

from pflab.data.sources import parse_bhav

OLD_TXT = """SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN,
ABC,EQ,10,11,9,10.5,10.5,10,100,1050,01-JAN-2020,5,INE000A01010,
ABC,BE,10,11,9,10.5,10.5,10,100,1050,01-JAN-2020,5,INE000A01010,
"""
UDIFF_TXT = """TradDt,BizDt,Sgmt,Src,FinInstrmTp,FinInstrmId,ISIN,TckrSymb,SctySrs,XpryDt,FininstrmActlXpryDt,StrkPric,OptnTp,FinInstrmNm,OpnPric,HghPric,LwPric,ClsPric,LastPric,PrvsClsgPric,UndrlygPric,SttlmPric,OpnIntrst,ChngInOpnIntrst,TtlTradgVol,TtlTrfVal,TtlNbOfTxsExctd,SsnId,NewBrdLotQty,Rmks,Rsvd1,Rsvd2,Rsvd3,Rsvd4
2024-07-08,2024-07-08,CM,NSE,STK,1,INE000A01010,ABC,EQ,,,,,ABC LTD,10,11,9,10.5,10.5,10,,10.5,,,100,1050,5,F1,1,,,,,
"""


def test_parse_both_formats():
    a, b = parse_bhav(OLD_TXT), parse_bhav(UDIFF_TXT)
    assert list(a.sym) == ["ABC"] and list(b.sym) == ["ABC"]
    assert a.close.iloc[0] == b.close.iloc[0] == 10.5


def test_schema_change_fails_loudly():
    with pytest.raises(ValueError, match="schema changed"):
        parse_bhav("SYMBOL,SERIES,PRICE\nABC,EQ,1\n")


def test_etf_rows_dropped():
    txt = OLD_TXT + "LIQUIDBEES,EQ,1000,1000,1000,1000,1000,1000,10,10000,01-JAN-2020,5,INF732E01037,\n"
    assert list(parse_bhav(txt).sym) == ["ABC"]

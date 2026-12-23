//+------------------------------------------------------------------+
//|                          Duo_Matin_S15_S20_v1.42_NewsOnly.mq5    |
//|  Duo S15 (15001) + S20 (20001) | 01:30–14:00 GMT+1 | News ±30m   |
//+------------------------------------------------------------------+
#property copyright "HYBRID AURELIS Suite"
#property version   "1.42"
#property strict

#include <Trade/Trade.mqh>
#include "../Include/AurelisPropGuard.mqh"

input long   InpMagicS15         = 15001;
input long   InpMagicS20         = 20001;
input double InpRiskUSD          = 30.0;
input double InpMaxHWMDrawdown   = 750.0;
input double InpDailyLossCap     = 140.0;
input int    InpStartHourGMT1    = 1;
input int    InpStartMinGMT1     = 30;
input int    InpEndHourGMT1      = 14;
input int    InpEndMinGMT1       = 0;
input int    InpNewsPauseMin     = 30;
input int    InpBreakoutBarsH4   = 12;

CTrade            g_trade;
CAurelisPropGuard g_guard;
int               g_ema100_m15   = INVALID_HANDLE;
int               g_atr14_m15    = INVALID_HANDLE;
int               g_atr14_h4     = INVALID_HANDLE;
datetime          g_last_m15     = 0;
datetime          g_last_h4      = 0;

int OnInit()
{
   g_guard.Init(InpMaxHWMDrawdown, InpDailyLossCap, InpRiskUSD, InpNewsPauseMin, InpNewsPauseMin);
   g_ema100_m15 = iMA(_Symbol, PERIOD_M15, 100, 0, MODE_EMA, PRICE_CLOSE);
   g_atr14_m15  = iATR(_Symbol, PERIOD_M15, 14);
   g_atr14_h4   = iATR(_Symbol, PERIOD_H4, 14);
   if(g_ema100_m15 == INVALID_HANDLE || g_atr14_m15 == INVALID_HANDLE || g_atr14_h4 == INVALID_HANDLE)
      return INIT_FAILED;
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(g_ema100_m15 != INVALID_HANDLE) IndicatorRelease(g_ema100_m15);
   if(g_atr14_m15  != INVALID_HANDLE) IndicatorRelease(g_atr14_m15);
   if(g_atr14_h4   != INVALID_HANDLE) IndicatorRelease(g_atr14_h4);
}

bool HasMagicOpen(long magic)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(PositionGetTicket(i) > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == magic)
         return true;
   }
   return false;
}

void CheckS15()
{
   datetime bar = iTime(_Symbol, PERIOD_M15, 0);
   if(bar == g_last_m15) return;
   g_last_m15 = bar;
   if(HasMagicOpen(InpMagicS15)) return;

   double ema[1], atr[1];
   if(CopyBuffer(g_ema100_m15, 0, 1, 1, ema) < 1 || CopyBuffer(g_atr14_m15, 0, 1, 1, atr) < 1) return;
   double vwap  = g_guard.CalculateSessionVWAP(_Symbol, PERIOD_M15, 96);
   double c1    = iClose(_Symbol, PERIOD_M15, 1);
   double c2    = iClose(_Symbol, PERIOD_M15, 2);
   if(vwap <= 0.0 || atr[0] <= 0.0) return;

   double sl_d = atr[0] * 1.5;
   double lot  = g_guard.CalculateLotForRisk(_Symbol, sl_d);
   if(lot <= 0.0) return;

   g_trade.SetExpertMagicNumber(InpMagicS15);
   if(c2 <= vwap && c1 > vwap && c1 > ema[0])
   {
      double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      g_trade.Buy(lot, _Symbol, ask, NormalizeDouble(ask - sl_d, _Digits), NormalizeDouble(ask + sl_d * 1.65, _Digits), "DUO_S15_v142");
   }
   else if(c2 >= vwap && c1 < vwap && c1 < ema[0])
   {
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      g_trade.Sell(lot, _Symbol, bid, NormalizeDouble(bid + sl_d, _Digits), NormalizeDouble(bid - sl_d * 1.65, _Digits), "DUO_S15_v142");
   }
}

void CheckS20()
{
   datetime bar = iTime(_Symbol, PERIOD_H4, 0);
   if(bar == g_last_h4) return;
   g_last_h4 = bar;
   if(HasMagicOpen(InpMagicS20)) return;

   double atr[1];
   if(CopyBuffer(g_atr14_h4, 0, 1, 1, atr) < 1 || atr[0] <= 0.0) return;
   int hi = iHighest(_Symbol, PERIOD_H4, MODE_HIGH, InpBreakoutBarsH4, 2);
   int lo = iLowest(_Symbol, PERIOD_H4, MODE_LOW, InpBreakoutBarsH4, 2);
   if(hi < 0 || lo < 0) return;

   double hh = iHigh(_Symbol, PERIOD_H4, hi);
   double ll = iLow(_Symbol, PERIOD_H4, lo);
   double c1 = iClose(_Symbol, PERIOD_H4, 1);

   double sl_d = atr[0] * 1.8;
   double lot  = g_guard.CalculateLotForRisk(_Symbol, sl_d);
   if(lot <= 0.0) return;

   g_trade.SetExpertMagicNumber(InpMagicS20);
   if(c1 > hh)
   {
      double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      g_trade.Buy(lot, _Symbol, ask, NormalizeDouble(ask - sl_d, _Digits), NormalizeDouble(ask + sl_d * 2.1, _Digits), "DUO_S20_v142");
   }
   else if(c1 < ll)
   {
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      g_trade.Sell(lot, _Symbol, bid, NormalizeDouble(bid + sl_d, _Digits), NormalizeDouble(bid - sl_d * 2.1, _Digits), "DUO_S20_v142");
   }
}

void OnTick()
{
   if(g_guard.IsRiskBreached()) return;
   if(!g_guard.IsInSessionGMT1(InpStartHourGMT1, InpStartMinGMT1, InpEndHourGMT1, InpEndMinGMT1)) return;
   if(g_guard.IsUSDHighImpactNewsWindow()) return;

   CheckS15();
   CheckS20();
}

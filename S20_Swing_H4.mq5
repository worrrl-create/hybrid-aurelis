//+------------------------------------------------------------------+
//|                                                 S20_Swing_H4.mq5 |
//|     Magic 20001 | $30/trade | Breakout H4 + ATR 14 (GMT+1)       |
//+------------------------------------------------------------------+
#property copyright "HYBRID AURELIS Suite"
#property version   "1.42"
#property strict

#include <Trade/Trade.mqh>
#include "../Include/AurelisPropGuard.mqh"

input long   InpMagic            = 20001;
input double InpRiskUSD          = 30.0;
input double InpMaxHWMDrawdown   = 750.0;
input double InpDailyLossCap     = 140.0;
input int    InpBreakoutBars     = 12;
input int    InpATRPeriod        = 14;
input double InpSL_ATR_Mult      = 1.8;
input double InpTP_RR            = 2.1;
input int    InpNewsPauseMin     = 30;

CTrade            g_trade;
CAurelisPropGuard g_guard;
int               g_atr_handle = INVALID_HANDLE;
datetime          g_last_bar   = 0;

int OnInit()
{
   g_trade.SetExpertMagicNumber(InpMagic);
   g_guard.Init(InpMaxHWMDrawdown, InpDailyLossCap, InpRiskUSD, InpNewsPauseMin, InpNewsPauseMin);
   g_atr_handle = iATR(_Symbol, PERIOD_H4, InpATRPeriod);
   return (g_atr_handle == INVALID_HANDLE) ? INIT_FAILED : INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(g_atr_handle != INVALID_HANDLE) IndicatorRelease(g_atr_handle);
}

bool HasOpenMagic()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(PositionGetTicket(i) > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
         return true;
   }
   return false;
}

void OnTick()
{
   if(g_guard.IsRiskBreached()) return;
   if(g_guard.IsUSDHighImpactNewsWindow()) return;

   datetime bar_time = iTime(_Symbol, PERIOD_H4, 0);
   if(bar_time == g_last_bar) return;
   g_last_bar = bar_time;

   if(HasOpenMagic()) return;

   double atr[1];
   if(CopyBuffer(g_atr_handle, 0, 1, 1, atr) < 1 || atr[0] <= 0.0) return;

   int hi_idx = iHighest(_Symbol, PERIOD_H4, MODE_HIGH, InpBreakoutBars, 2);
   int lo_idx = iLowest(_Symbol, PERIOD_H4, MODE_LOW, InpBreakoutBars, 2);
   if(hi_idx < 0 || lo_idx < 0) return;

   double hh = iHigh(_Symbol, PERIOD_H4, hi_idx);
   double ll = iLow(_Symbol, PERIOD_H4, lo_idx);
   double close = iClose(_Symbol, PERIOD_H4, 1);

   double sl_dist = atr[0] * InpSL_ATR_Mult;
   double lot = g_guard.CalculateLotForRisk(_Symbol, sl_dist);
   if(lot <= 0.0) return;

   if(close > hh)
   {
      double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      g_trade.Buy(lot, _Symbol, ask, NormalizeDouble(ask - sl_dist, _Digits), NormalizeDouble(ask + sl_dist * InpTP_RR, _Digits), "S20_Swing_H4");
   }
   else if(close < ll)
   {
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      g_trade.Sell(lot, _Symbol, bid, NormalizeDouble(bid + sl_dist, _Digits), NormalizeDouble(bid - sl_dist * InpTP_RR, _Digits), "S20_Swing_H4");
   }
}

//+------------------------------------------------------------------+
//|                                                   QUANT_v7_3.mq5 |
//| Magic 73001 | $30 | Donchian 24 + EMA 200 + BB Squeeze + ATR 14  |
//+------------------------------------------------------------------+
#property copyright "HYBRID AURELIS Suite"
#property version   "7.30"
#property strict

#include <Trade/Trade.mqh>
#include "../Include/AurelisPropGuard.mqh"

input long   InpMagic            = 73001;
input double InpRiskUSD          = 30.0;
input double InpMaxHWMDrawdown   = 750.0;
input double InpDailyLossCap     = 140.0;
input int    InpDonchianPeriod   = 24;
input int    InpEMA200Period     = 200;
input int    InpBBPeriod         = 20;
input double InpBBSqueezeRatio   = 0.85;
input int    InpATRPeriod        = 14;
input double InpSL_ATR_Mult      = 1.6;
input double InpTP_RR            = 2.0;
input int    InpNewsPauseMin     = 30;

CTrade            g_trade;
CAurelisPropGuard g_guard;
int               g_ema200 = INVALID_HANDLE;
int               g_bb     = INVALID_HANDLE;
int               g_atr    = INVALID_HANDLE;
datetime          g_last   = 0;

int OnInit()
{
   g_trade.SetExpertMagicNumber(InpMagic);
   g_guard.Init(InpMaxHWMDrawdown, InpDailyLossCap, InpRiskUSD, InpNewsPauseMin, InpNewsPauseMin);
   g_ema200 = iMA(_Symbol, PERIOD_H1, InpEMA200Period, 0, MODE_EMA, PRICE_CLOSE);
   g_bb     = iBands(_Symbol, PERIOD_H1, InpBBPeriod, 0, 2.0, PRICE_CLOSE);
   g_atr    = iATR(_Symbol, PERIOD_H1, InpATRPeriod);
   if(g_ema200 == INVALID_HANDLE || g_bb == INVALID_HANDLE || g_atr == INVALID_HANDLE)
      return INIT_FAILED;
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(g_ema200 != INVALID_HANDLE) IndicatorRelease(g_ema200);
   if(g_bb     != INVALID_HANDLE) IndicatorRelease(g_bb);
   if(g_atr    != INVALID_HANDLE) IndicatorRelease(g_atr);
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

   datetime bar = iTime(_Symbol, PERIOD_H1, 0);
   if(bar == g_last) return;
   g_last = bar;

   if(HasOpenMagic()) return;

   double ema[1], atr[1], up[20], lo[20];
   if(CopyBuffer(g_ema200, 0, 1, 1, ema) < 1) return;
   if(CopyBuffer(g_atr, 0, 1, 1, atr) < 1 || atr[0] <= 0.0) return;
   if(CopyBuffer(g_bb, 1, 1, 20, up) < 20 || CopyBuffer(g_bb, 2, 1, 20, lo) < 20) return;

   double cur_bw = up[0] - lo[0];
   double avg_bw = 0.0;
   for(int i = 0; i < 20; i++) avg_bw += (up[i] - lo[i]);
   avg_bw /= 20.0;
   bool squeeze_ok = (avg_bw > 0.0) && (cur_bw / avg_bw <= InpBBSqueezeRatio || cur_bw / avg_bw > 1.0);
   if(!squeeze_ok) return;

   int hi = iHighest(_Symbol, PERIOD_H1, MODE_HIGH, InpDonchianPeriod, 2);
   int li = iLowest(_Symbol, PERIOD_H1, MODE_LOW, InpDonchianPeriod, 2);
   if(hi < 0 || li < 0) return;

   double d_high = iHigh(_Symbol, PERIOD_H1, hi);
   double d_low  = iLow(_Symbol, PERIOD_H1, li);
   double close  = iClose(_Symbol, PERIOD_H1, 1);

   double sl_d = atr[0] * InpSL_ATR_Mult;
   double lot  = g_guard.CalculateLotForRisk(_Symbol, sl_d);
   if(lot <= 0.0) return;

   if(close > d_high && close > ema[0])
   {
      double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      g_trade.Buy(lot, _Symbol, ask, NormalizeDouble(ask - sl_d, _Digits), NormalizeDouble(ask + sl_d * InpTP_RR, _Digits), "QUANT_v7_3");
   }
   else if(close < d_low && close < ema[0])
   {
      double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      g_trade.Sell(lot, _Symbol, bid, NormalizeDouble(bid + sl_d, _Digits), NormalizeDouble(bid - sl_d * InpTP_RR, _Digits), "QUANT_v7_3");
   }
}

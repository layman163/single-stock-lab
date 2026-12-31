# Protective OCO opening prints

Against 5bc8187 the isolated DipBracket regression sold at Stop 91.6 on
OHLC (100,101,90,96) although the live Limit 98.2 was executable at 100.
The Studio BackBroker now checks that target first only on an executable
opening print for adjacent active GTC Stop/Limit siblings closing the
position in full. It retains stop-first order between levels, never infers
an intraday path and does not bring forward bracket activation. This uses
BackBroker's private OCO tables. Run both test_stateful_pine and
test_daily_pine with isolation enabled on broker upgrades.

Before and after the change, isolated verify_causal_ports.run with source
demo produced identical fills, equity and counters for Pine_AHxkEMXm (159
fills), Pine_FMZ_DipBracket (167), Pine_FMZ_MeanBracket (18) and
Pine_FMZ_SqueezeShort (24). check_prefix passed all 24 comparisons per
version (trend/cycle/shock 768 against 257 and 513). Only SqueezeShort
changed full trace hashes, trend 2441edfd → c231794d (20 fills) and
shock f5cbec99 → ec68e73d (44 fills). Direction/time hashes still match.
The current catalog uses the corrected hashes. Historical reports and
Windows evaluations are untouched. Other input data may expose gaps
for any of these four strategies or custom strategies with equivalent pairs.

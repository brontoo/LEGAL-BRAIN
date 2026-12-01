# Regression test results

The installed-dependency offline suite ran 1,584 historical test methods with both formerly failing import subcases passing. The original office test assertions continue to check the stable stage mapping and Arabic names using the shared registry. The previous guided workflow and the Knowledge Hub have their own browser smokes. [Regression results](regression-test-results.json)


Post-migration regression runs passed 12 Phase 3B methods covering 32 flag combinations, seven Phase 3C integration methods and six parser/citation methods. The ordinary frontend production build, lint and all 45 input checks passed. Chromium passed the Studio, legacy guided workflow and Knowledge Hub scenarios. Fixture-provider independence and production integrations remain separate.

The isolated demo build and Chromium canary passed 10 route and viewport combinations, six interactions, 30 guarded operations and two fixed sample responses. The Studio catalog returned HTTP 403 and the canary received zero upstream calls.

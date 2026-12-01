# Regression results

The installed-dependency offline Python suite executed 1,584 methods with zero failures or skips. Disposable migration regressions passed 12 Phase 3B methods with 32 feature-flag cases, seven Phase 3C Knowledge Hub methods, six parser and citation methods, and nine Phase 3D Studio methods. Chromium covered CLM, the guided workflow, the Drafting Studio and the Knowledge Hub. [Detailed counts](regression-test-results.json)

Phase 4A passed five deterministic tests and eight scoped integration methods. Frontend input validation passed 45 checks. ESLint, TypeScript, and both ordinary and demo production builds passed. The demo browser run passed 10 route and viewport pairs, denied 30 operations, denied the CLM catalog in a separate probe, and made zero requests to its upstream canary.

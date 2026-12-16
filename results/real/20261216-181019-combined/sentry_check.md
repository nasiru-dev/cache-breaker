# Sentry span check (spans dataset, queried via the Sentry API)

28/28 sessions passed all checks.

| Variant | Status | Trace | invoke_agent | chat ok / calls | chat error spans / expected (retries + final failure) | tools | tool errors | token match | Sentry gen_ai.cost (USD) | our cost (USD) | OK |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | ok | d5f6fd99f2914d259abde86eb5a687a3 | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.039718 | 0.039718 | yes |
| fixed | ok | c29fdaf2dd2d42efa83d22039e446450 | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.025041 | 0.025041 | yes |
| baseline | ok | 8b3c79653b2e4712972dcdcb325ce389 | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.044887 | 0.044887 | yes |
| fixed | ok | 141566e0e08340548561e5e71c825ad8 | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.025186 | 0.025186 | yes |
| baseline | ok | 4908e20dde87409f8df5c02de130d245 | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.043835 | 0.043835 | yes |
| fixed | ok | cbffde519fb74af780becdfc1b041ec2 | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.024693 | 0.024693 | yes |
| baseline | ok | 467a7856cae5487f8e034ba84a23b63a | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.041590 | 0.041590 | yes |
| fixed | failed | 4fe9cac77014403b8fceba2aef2746e7 | 2 | 3/3 | 6/6 | 2/2 | 0/0 | 3/3 | 0.005794 | 0.005794 | yes |
| fixed | failed | adb1017a8a884b8abff59cbc886fbeb1 | 1 | 0/0 | 6/6 | 0/0 | 0/0 | 0/0 | 0.000000 | 0.000000 | yes |
| baseline | failed | 925eac46649a426fbaea187e6c2a9240 | 1 | 1/1 | 6/6 | 1/1 | 0/0 | 1/1 | 0.001682 | 0.001682 | yes |
| baseline | failed | 736a2cdfceba4a40a0f2e443241c0f67 | 1 | 0/0 | 6/6 | 0/0 | 0/0 | 0/0 | 0.000000 | 0.000000 | yes |
| fixed | failed | 52697cfcdecf469faa1fb3a8f8466abc | 1 | 0/0 | 6/6 | 0/0 | 0/0 | 0/0 | 0.000000 | 0.000000 | yes |
| fixed | failed | ff00a5ca08db4a648ada335f698858cc | 6 | 12/12 | 13/13 | 7/7 | 1/1 | 12/12 | 0.020106 | 0.020106 | yes |
| baseline | ok | c4d057cb9c4c46098e74299c793b739b | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.048621 | 0.048621 | yes |
| fixed | failed | e663761f387548d5989f98404e46cf3e | 4 | 8/8 | 6/6 | 5/5 | 0/0 | 8/8 | 0.015059 | 0.015059 | yes |
| fixed | ok | a75f37894a2b4f408796700f3ea33e80 | 8 | 15/15 | 15/15 | 7/7 | 1/1 | 15/15 | 0.028370 | 0.028370 | yes |
| baseline | ok | 5d3e573625e74045a7729a8ba41909fe | 8 | 15/15 | 8/8 | 7/7 | 1/1 | 15/15 | 0.040432 | 0.040432 | yes |
| fixed | ok | a73a76ed5a7043659222f3188cdf716b | 8 | 15/15 | 3/3 | 7/7 | 1/1 | 15/15 | 0.029980 | 0.029980 | yes |
| baseline | ok | 444925e5e79f48f8b0726937829d2a9f | 8 | 15/15 | 1/1 | 7/7 | 1/1 | 15/15 | 0.040941 | 0.040941 | yes |
| fixed | ok | c7c805cdbe6e45c2913dd1c353c3c132 | 8 | 15/15 | 2/2 | 7/7 | 1/1 | 15/15 | 0.027927 | 0.027927 | yes |
| baseline | ok | 09dd90a1fcb14a9bb14bfd495ad52d88 | 8 | 15/15 | 9/9 | 7/7 | 1/1 | 15/15 | 0.038495 | 0.038495 | yes |
| fixed | ok | d203c2c099464f59bb70baf02211b03e | 8 | 15/15 | 2/2 | 7/7 | 1/1 | 15/15 | 0.027059 | 0.027059 | yes |
| baseline | ok | 5a467a3cf31b4933955c5c510d458b6e | 8 | 15/15 | 6/6 | 7/7 | 1/1 | 15/15 | 0.042143 | 0.042143 | yes |
| fixed | ok | 44bfbe15d01c4cc897d45ac2bd6ddc01 | 8 | 15/15 | 1/1 | 7/7 | 1/1 | 15/15 | 0.024764 | 0.024764 | yes |
| baseline | ok | 04ba4bd6f2fc444bb596b459dd89867a | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.042110 | 0.042110 | yes |
| fixed | ok | 62c8a841d374466bb41184a6b560bb92 | 8 | 15/15 | 3/3 | 7/7 | 1/1 | 15/15 | 0.027576 | 0.027576 | yes |
| baseline | ok | 1e86981a3d3546a48556bfafe72a497b | 8 | 15/15 | 0/0 | 7/7 | 1/1 | 15/15 | 0.040612 | 0.040612 | yes |
| fixed | failed | 2dd4302252a04d6bbb53c66fce2f80f1 | 7 | 13/13 | 1/1 | 7/7 | 1/1 | 13/13 | 0.018290 | 0.018290 | yes |

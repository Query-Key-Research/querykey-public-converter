# QKey Converter Extensions (JavaScript)

**Document Role:** Unclassified
**Author:** legacy/not tracked
**Maintainer:** legacy/not tracked
**Created:** legacy/not tracked
**Last Updated:** 2026-03-24
**Source Of Truth:** This document

The public converter now exposes the same extension registry as the commercial
edition. Dropping modules into this folder keeps the layout identical, making
it easy to port extensions between builds.

## Bundled extensions

- `textRecordsExtension.js` – reconstructs metadata/schema/record arrays when
	callers pass `{ asRecords: true }` to `parseText`, keeping the JS build in
	lockstep with the Python edition.
- `jsonFormatExtension.js` – registers the `json` format with dedicated parse
	and stringify helpers.
- `timingExtension.js` – captures `before/after` timing for text conversions
	and stores the metrics inside `ctx.meta._timing`.

These files are auto-registered inside `js/qkeyConverter.js`, so importing the
converter automatically enables them.

## Authoring a custom extension

Create a module that exports an object with an `id` (or `name`) plus any hooks
or format handlers you need:

```js
export default {
	id: 'my-awesome-extension',
	beforeParseText(ctx) {
		// inspect or mutate ctx.input / ctx.options
	},
	afterParseText(ctx) {
		// ctx.result contains the parsed document
	},
	formats: {
		yaml: {
			parse(target, options, helpers) {
				return yaml.load(target);
			},
			stringify(payload) {
				return yaml.dump(payload);
			}
		}
	}
};
```

Register the extension once (ideally inside the same file or in your app
entry point):

```js
import QKeyConverter from '../qkeyConverter.js';
import myExtension from './extensions/myExtension.js';

QKeyConverter.use(myExtension);
```

Hook names can be provided in either snake_case (`before_parse_text`) or
camelCase (`beforeParseText`). Each hook receives a mutable context object that
always includes `{ stage, format, options }` plus `input`, `result`, or `data`
depending on the lifecycle stage.

Format handlers follow the `(payload, options, helpers)` signature. The
`helpers` argument includes `{ qkey: QKeyConverter }` so community extensions
can call the core APIs without importing the class again.

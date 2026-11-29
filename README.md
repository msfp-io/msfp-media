# MSFP Media

A language for media: what a title is, what a copy of it is, and how a
caller lists them, asks to play one, fetches it and reports on the
playback. A carrier brings it between two ends and decides who may use
it: [MSFP](https://github.com/msfp-io/msfp-spec) between servers, a
product's own API between its players and its server.

- [The specification, version 0 (draft)](spec/v0/README.md)
- [The registry](spec/registry.md): the values of the open fields that
  describe media
- [The test vectors](vectors/README.md), and
  [their generator](tools/vectors/)
- [The conformance checks](conformance/README.md): a source's checks,
  run through a carrier, and the readers' self-test

## How it's made

MSFP Media's maintainer defines its scope, design and rules, and retains
authority over design decisions. Claude (Anthropic's AI) writes most of the
text within those rules. Claude's commits carry a `Co-Authored-By: Claude`
trailer.

## Licence

The specification: [CC BY 4.0](LICENSE). The test vectors
(`vectors/`): [CC0 1.0](vectors/LICENSE), no conditions. The
conformance checks (`conformance/`): [MIT](conformance/LICENSE).

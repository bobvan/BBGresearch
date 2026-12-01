# Commit hashes cited in these pages: old to new

This repository's history was rewritten once, before it was made public, to remove material that does not belong in
a public record (the conference papers themselves, reviewer correspondence, a photograph's embedded position, and a
few values that could locate a private site: see `site-privacy-and-rounding.md`). A rewrite changes every commit hash.

Pages and commit messages written before the rewrite cite commits by their OLD hashes, usually abbreviated to seven
characters. [`commit-hash-lookup.tsv`](commit-hash-lookup.tsv) lists each old hash and the hash that commit has now.
To resolve a citation:

    grep '^<old hash prefix>' docs/reference/commit-hash-lookup.tsv

An old hash that is not in the table belonged to a commit that touched only removed material, or to a branch that was
not carried over. Hashes cited after the rewrite are current and need no lookup. Commit dates and authors are unchanged.

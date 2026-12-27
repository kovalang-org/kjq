## kjq 0.2.0

- The command reads the environment only when the filter needs it.
- Build from source with Kova 0.3.0. The C header is unchanged. Kova callers can drop `import kjq::c_api`: the C bindings are now private to the package. The `eval::Host.on_result` callback still takes the same arguments; spell its type `c fn` instead of `export fn`.

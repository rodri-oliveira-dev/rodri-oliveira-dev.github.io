// Temporary deny-all entrypoint for infrastructure validation only.
// The gateway implementation and its tests belong to issue #360.
export default {
  fetch() {
    return new Response(JSON.stringify({ code: "temporarily_unavailable" }), {
      status: 503,
      headers: {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
      },
    });
  },
};

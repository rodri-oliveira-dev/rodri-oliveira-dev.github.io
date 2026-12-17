(() => {
  "use strict";

  const translations = {
    en: {
      lang: "en",
      title: "Page not found",
      message: "The address may have changed or been entered incorrectly.",
      skip: "Skip to content",
      home: "Home",
      articles: "Explore articles",
      articlesUrl: "/en/articles/",
    },
    es: {
      lang: "es-419",
      title: "Página no encontrada",
      message: "Es posible que la dirección haya cambiado o que sea incorrecta.",
      skip: "Saltar al contenido",
      home: "Inicio",
      articles: "Explorar artículos",
      articlesUrl: "/es/articulos/",
    },
  };
  const match = /^\/(en|es)(?:\/|$)/.exec(window.location.pathname);
  if (!match) return;

  const language = match[1];
  const translation = translations[language];
  const homeUrl = `/${language}/`;
  const home = document.querySelector(".hero-actions .primary");
  const articles = document.querySelector(".hero-actions .secondary");

  document.documentElement.lang = translation.lang;
  document.title = `${translation.title} | Rodrigo de Oliveira`;
  document.getElementById("error-title").textContent = translation.title;
  document.querySelector(".hero-copy").textContent = translation.message;
  document.querySelector(".skip-link").textContent = translation.skip;
  document.querySelector(".brand").href = homeUrl;
  home.textContent = translation.home;
  home.href = homeUrl;
  articles.textContent = translation.articles;
  articles.href = translation.articlesUrl;
})();

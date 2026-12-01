import logo from "../../../design-system/logo.svg";

export function App() {
  return (
    <div className="site-shell min-h-screen antialiased">
      <header className="masthead">
        <div className="brand" aria-label="阅澜 Yuelane">
          <img className="brand-mark" src={logo} alt="" />
          <span className="brand-name">阅澜</span>
        </div>
        <span className="masthead-note" lang="en">
          Read beyond the words.
        </span>
      </header>

      <main className="main-content">
        <div className="introduction">
          <p className="introduction-label">为阅读留一段安静的时间</p>
          <h1>
            在文字之间，<br />
            读见更广阔的世界。
          </h1>
          <p className="introduction-copy">
            一篇文章，一种新的视角。
            <br />
            在阅读中理解，在理解中抵达更远的地方。
          </p>
        </div>
        <div className="reading-note" aria-hidden="true" lang="en">
          <span>Read slowly.</span>
          <span>See more.</span>
        </div>
      </main>

      <footer className="footer">
        <span>阅澜</span>
        <span lang="en">Read beyond the words.</span>
      </footer>
    </div>
  );
}

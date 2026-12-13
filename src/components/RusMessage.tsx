import React, { useMemo, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import WebView from "react-native-webview";
import Clipboard from "@react-native-clipboard/clipboard";

type Part = { kind: "text"; value: string } | { kind: "code"; language: string; value: string };

function splitMessage(value: string): Part[] {
  const parts: Part[] = [];
  const pattern = /```([\w-]*)\n([\s\S]*?)```/g;
  let cursor = 0;
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(value)) !== null) {
    if (match.index > cursor) parts.push({ kind: "text", value: value.slice(cursor, match.index) });
    parts.push({ kind: "code", language: (match[1] || "text").toLowerCase(), value: match[2].replace(/\n$/, "") });
    cursor = pattern.lastIndex;
  }
  if (cursor < value.length) parts.push({ kind: "text", value: value.slice(cursor) });
  return parts;
}

function InlineText({ value }: { value: string }) {
  const pieces = value.split(/(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*)/g);
  return <Text>{pieces.map((piece, index) => {
    if (piece.startsWith("`") && piece.endsWith("`")) return <Text key={index} style={styles.inlineCode}>{piece.slice(1, -1)}</Text>;
    if (piece.startsWith("**") && piece.endsWith("**")) return <Text key={index} style={styles.bold}>{piece.slice(2, -2)}</Text>;
    if (piece.startsWith("*") && piece.endsWith("*")) return <Text key={index} style={styles.italic}>{piece.slice(1, -1)}</Text>;
    return <Text key={index}>{piece}</Text>;
  })}</Text>;
}

function TextMarkdown({ value }: { value: string }) {
  const lines = value.split("\n");
  return <View style={styles.textPart}>{lines.map((line, index) => {
    const trimmed = line.trim();
    if (!trimmed) return <View key={index} style={styles.lineGap} />;
    const heading = trimmed.match(/^(#{1,3})\s+(.+)$/);
    if (heading) return <Text key={index} style={[styles.body, heading[1].length === 1 ? styles.h1 : heading[1].length === 2 ? styles.h2 : styles.h3]}><InlineText value={heading[2]} /></Text>;
    const status = trimmed.match(/^>\s*\[!(SUCCESS|NOTE|WARNING|ERROR)\]\s*(.*)$/i);
    if (status) {
      const kind = status[1].toLowerCase();
      return <View key={index} style={[styles.statusCard, kind === "success" ? styles.success : kind === "warning" || kind === "error" ? styles.warning : styles.note]}>
        <Text style={styles.statusTitle}>{kind.toUpperCase()}</Text><Text style={styles.body}><InlineText value={status[2]} /></Text>
      </View>;
    }
    if (/^[-*]\s+/.test(trimmed)) return <View key={index} style={styles.listRow}><Text style={styles.bullet}>•</Text><View style={styles.listText}><InlineText value={trimmed.replace(/^[-*]\s+/, "")} /></View></View>;
    if (/^\d+[.)]\s+/.test(trimmed)) return <View key={index} style={styles.listRow}><Text style={styles.bullet}>{trimmed.match(/^\d+/)?.[0]}.</Text><View style={styles.listText}><InlineText value={trimmed.replace(/^\d+[.)]\s+/, "")} /></View></View>;
    if (trimmed.startsWith("> ")) return <View key={index} style={styles.quote}><Text style={styles.body}><InlineText value={trimmed.slice(2)} /></Text></View>;
    return <Text key={index} style={styles.body}><InlineText value={line} /></Text>;
  })}</View>;
}

function CodeArtifact({ language, value }: { language: string; value: string }) {
  const [preview, setPreview] = useState(false);
  const [copied, setCopied] = useState(false);
  const isHtml = language === "html" || language === "htm";
  return <View style={styles.codeCard}>
    <View style={styles.codeHeader}>
      <View><Text style={styles.artifactLabel}>{isHtml ? "HTML ARTIFACT" : "CODE BLOCK"}</Text><Text style={styles.language}>{language.toUpperCase()}</Text></View>
      <View style={styles.codeActions}><Pressable onPress={() => { Clipboard.setString(value); setCopied(true); setTimeout(() => setCopied(false), 1600); }} style={styles.copyButton}><Text style={styles.copyText}>{copied ? "Copied!" : "Copy"}</Text></Pressable>{isHtml ? <Pressable onPress={() => setPreview(!preview)} style={styles.previewButton}><Text style={styles.previewText}>{preview ? "View code" : "Preview"}</Text></Pressable> : null}</View>
    </View>
    {isHtml && preview
      ? <View style={styles.previewFrame}><WebView originWhitelist={["about:blank"]} source={{ html: value }} javaScriptEnabled domStorageEnabled={false} allowFileAccess={false} allowUniversalAccessFromFileURLs={false} mixedContentMode="never" /></View>
      : <ScrollView horizontal style={styles.codeScroll}><Text selectable style={styles.codeText}>{value}</Text></ScrollView>}
  </View>;
}

export default function RusMessage({ text }: { text: string }) {
  const parts = useMemo(() => splitMessage(text), [text]);
  return <View style={styles.root}>{parts.map((part, index) => part.kind === "code"
    ? <CodeArtifact key={index} language={part.language} value={part.value} />
    : <TextMarkdown key={index} value={part.value} />)}</View>;
}

const styles = StyleSheet.create({
  root: { width: "100%", gap: 9 },
  textPart: { gap: 3 },
  body: { color: "#F3F3F5", fontSize: 15, lineHeight: 23 },
  h1: { fontSize: 21, lineHeight: 28, fontWeight: "700", marginTop: 5 },
  h2: { fontSize: 18, lineHeight: 25, fontWeight: "700", marginTop: 5 },
  h3: { fontSize: 16, lineHeight: 23, fontWeight: "700", marginTop: 4 },
  bold: { fontWeight: "700" },
  italic: { fontStyle: "italic" },
  inlineCode: { color: "#B6E3C4", backgroundColor: "#202A24", fontFamily: "monospace" },
  lineGap: { height: 5 },
  listRow: { flexDirection: "row", alignItems: "flex-start", gap: 8, paddingLeft: 3 },
  bullet: { color: "#B8B8C2", fontSize: 15, lineHeight: 23 },
  listText: { flex: 1 },
  quote: { borderLeftWidth: 3, borderLeftColor: "#62626D", paddingLeft: 10, marginVertical: 3 },
  statusCard: { borderWidth: 1, borderRadius: 11, padding: 10, gap: 4, marginVertical: 4 },
  success: { backgroundColor: "#10251A", borderColor: "#286844" },
  warning: { backgroundColor: "#2A2114", borderColor: "#785B2B" },
  note: { backgroundColor: "#171F2D", borderColor: "#344E70" },
  statusTitle: { color: "#A9DDBA", fontSize: 10, fontWeight: "800", letterSpacing: 1 },
  codeCard: { backgroundColor: "#09090C", borderColor: "#34343D", borderWidth: 1, borderRadius: 13, overflow: "hidden", marginVertical: 5 },
  codeHeader: { paddingHorizontal: 12, paddingVertical: 9, backgroundColor: "#17171C", flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  artifactLabel: { color: "#A8DDB9", fontSize: 10, fontWeight: "800", letterSpacing: 1 },
  language: { color: "#85858F", fontSize: 10, marginTop: 2 },
  codeActions: { flexDirection: "row", alignItems: "center", gap: 7 },
  copyButton: { backgroundColor: "#25252D", borderColor: "#454550", borderWidth: 1, paddingHorizontal: 12, paddingVertical: 7, borderRadius: 8 },
  copyText: { color: "#F0F0F4", fontSize: 12, fontWeight: "700" },
  previewButton: { backgroundColor: "#25372C", borderColor: "#3B7451", borderWidth: 1, paddingHorizontal: 12, paddingVertical: 7, borderRadius: 8 },
  previewText: { color: "#B7E4C5", fontSize: 12, fontWeight: "700" },
  codeScroll: { maxHeight: 460, padding: 12 },
  codeText: { color: "#D9E6DC", fontSize: 12, lineHeight: 19, fontFamily: "monospace" },
  previewFrame: { height: 360, backgroundColor: "#FFFFFF" }
});

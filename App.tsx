import React, { useState } from "react";
import {
  Image,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StatusBar,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

const RUS_ICON =
  "https://cdn.phototourl.com/anon/2026-12-06-673a4170-1b5e-47c3-bc13-a7163cd95300.png";

type Message = { id: number; role: "user" | "rus"; text: string };

export default function App() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationCount, setConversationCount] = useState(0);

  function newConversation() {
    setMessages([]);
    setPrompt("");
    setConversationCount((count) => count + 1);
    setDrawerOpen(false);
  }

  function sendMessage() {
    const text = prompt.trim();
    if (!text) return;
    setMessages((current) => [
      ...current,
      { id: Date.now(), role: "user", text },
    ]);
    setPrompt("");
    // The AI backend will be connected in a later milestone.
  }

  return (
    <View style={styles.root}>
      <StatusBar barStyle="light-content" backgroundColor="#000000" />
      <View style={styles.topBar}>
        <Pressable style={styles.topButton} onPress={() => setDrawerOpen(true)}>
          <Text style={styles.brandMark}>R</Text>
        </Pressable>
        <Pressable style={styles.topButton} onPress={newConversation}>
          <Text style={styles.topIcon}>＋</Text>
        </Pressable>
        <View style={styles.topSpacer} />
        <Pressable style={styles.topButton} onPress={() => setDrawerOpen(true)}>
          <Text style={styles.topIcon}>⋮</Text>
        </Pressable>
      </View>

      <KeyboardAvoidingView
        style={styles.content}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <ScrollView
          style={styles.messages}
          contentContainerStyle={messages.length ? styles.messageList : styles.welcome}
          keyboardShouldPersistTaps="handled"
        >
          {messages.length === 0 ? (
            <View style={styles.welcomeContent}>
              <Image source={{ uri: RUS_ICON }} style={styles.mascot} />
              <Text style={styles.greeting}>Hey there. What should we build today?</Text>
              <Text style={styles.subtitle}>I'm RUS. Ready when you are.</Text>
            </View>
          ) : (
            messages.map((message) => (
              <View
                key={message.id}
                style={[
                  styles.messageBubble,
                  message.role === "user" ? styles.userBubble : styles.rusBubble,
                ]}
              >
                <Text style={styles.messageText}>{message.text}</Text>
              </View>
            ))
          )}
        </ScrollView>

        <View style={styles.composerWrap}>
          <View style={styles.composerMeta}>
            <Text style={styles.metaText}>▣  This Device</Text>
            <Text style={styles.metaText}>RUS Base  ▾</Text>
          </View>
          <View style={styles.composer}>
            <TextInput
              value={prompt}
              onChangeText={setPrompt}
              placeholder="Message RUS..."
              placeholderTextColor="#777780"
              style={styles.input}
              multiline
              maxLength={6000}
              returnKeyType="default"
            />
            <View style={styles.composerActions}>
              <Pressable style={styles.actionButton} onPress={() => {}}>
                <Text style={styles.actionIcon}>＋</Text>
              </Pressable>
              <Text style={styles.composerHint}>RUS is learning</Text>
              <View style={styles.actionSpacer} />
              <Pressable
                style={[styles.sendButton, !prompt.trim() && styles.sendDisabled]}
                onPress={sendMessage}
                disabled={!prompt.trim()}
              >
                <Text style={styles.sendIcon}>↑</Text>
              </Pressable>
            </View>
          </View>
          <Text style={styles.disclaimer}>RUS preview · AI connection coming next</Text>
        </View>
      </KeyboardAvoidingView>

      {drawerOpen && (
        <View style={styles.drawerLayer}>
          <Pressable style={styles.scrim} onPress={() => setDrawerOpen(false)} />
          <View style={styles.drawer}>
            <View style={styles.drawerBrand}>
              <Image source={{ uri: RUS_ICON }} style={styles.drawerMascot} />
              <Text style={styles.drawerTitle}>RUS</Text>
              <Text style={styles.drawerVersion}>Personal AI · Preview</Text>
            </View>
            <Pressable style={styles.newConversation} onPress={newConversation}>
              <Text style={styles.newConversationText}>＋   New Conversation</Text>
            </Pressable>
            <Pressable style={styles.drawerItem} onPress={() => setDrawerOpen(false)}>
              <Text style={styles.drawerItemText}>◷   Conversation History</Text>
            </Pressable>
            <Pressable style={styles.drawerItem} onPress={() => setDrawerOpen(false)}>
              <Text style={styles.drawerItemText}>✧   Tools & Plugins</Text>
            </Pressable>
            <View style={styles.drawerBottom}>
              <Text style={styles.statusLabel}>SYSTEM STATUS</Text>
              <Text style={styles.statusValue}>●  Idle</Text>
              <Pressable style={styles.drawerItem} onPress={() => setDrawerOpen(false)}>
                <Text style={styles.drawerItemText}>⚙   Settings</Text>
              </Pressable>
            </View>
          </View>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#000000" },
  topBar: {
    height: 58,
    paddingHorizontal: 12,
    flexDirection: "row",
    alignItems: "center",
    borderBottomWidth: 1,
    borderBottomColor: "#111114",
  },
  topButton: {
    width: 48,
    height: 46,
    alignItems: "center",
    justifyContent: "center",
  },
  brandMark: { color: "#F1F1F4", fontSize: 25, fontWeight: "700" },
  topIcon: { color: "#C5C5CC", fontSize: 27 },
  topSpacer: { flex: 1 },
  content: { flex: 1 },
  messages: { flex: 1 },
  welcome: { flexGrow: 1, justifyContent: "center", alignItems: "center", padding: 28 },
  welcomeContent: { alignItems: "center", width: "100%", marginTop: -20 },
  mascot: { width: 118, height: 118, resizeMode: "contain", marginBottom: 28 },
  greeting: {
    color: "#F4F4F6",
    fontSize: 25,
    lineHeight: 34,
    fontWeight: "400",
    textAlign: "center",
  },
  subtitle: { color: "#777780", fontSize: 14, marginTop: 12 },
  messageList: { padding: 18, paddingBottom: 28, gap: 14 },
  messageBubble: { maxWidth: "88%", borderRadius: 20, padding: 14 },
  userBubble: { alignSelf: "flex-end", backgroundColor: "#242428" },
  rusBubble: { alignSelf: "flex-start", backgroundColor: "#101013" },
  messageText: { color: "#F3F3F5", fontSize: 16, lineHeight: 23 },
  composerWrap: { paddingHorizontal: 14, paddingBottom: 12, paddingTop: 8 },
  composerMeta: { flexDirection: "row", gap: 18, paddingHorizontal: 12, paddingBottom: 10 },
  metaText: { color: "#8E8E98", fontSize: 13 },
  composer: {
    minHeight: 118,
    borderWidth: 1,
    borderColor: "#34343B",
    borderRadius: 25,
    backgroundColor: "#111115",
    paddingHorizontal: 16,
    paddingTop: 14,
    paddingBottom: 10,
  },
  input: { color: "#F5F5F7", fontSize: 16, minHeight: 38, maxHeight: 110, textAlignVertical: "top" },
  composerActions: { flexDirection: "row", alignItems: "center", marginTop: 8 },
  actionButton: { width: 34, height: 34, alignItems: "center", justifyContent: "center" },
  actionIcon: { color: "#D7D7DE", fontSize: 25 },
  composerHint: { color: "#8E8E98", fontSize: 12, marginLeft: 7 },
  actionSpacer: { flex: 1 },
  sendButton: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: "#E7E7EB",
    alignItems: "center",
    justifyContent: "center",
  },
  sendDisabled: { backgroundColor: "#34343B" },
  sendIcon: { color: "#111115", fontSize: 24, fontWeight: "600", marginTop: -2 },
  disclaimer: { color: "#55555D", fontSize: 10, textAlign: "center", marginTop: 9 },
  drawerLayer: { ...StyleSheet.absoluteFillObject, flexDirection: "row" },
  scrim: { ...StyleSheet.absoluteFillObject, backgroundColor: "rgba(0,0,0,0.62)" },
  drawer: {
    width: "84%",
    maxWidth: 340,
    height: "100%",
    backgroundColor: "#09090B",
    paddingHorizontal: 18,
    paddingTop: 58,
    paddingBottom: 18,
    borderRightWidth: 1,
    borderRightColor: "#242429",
  },
  drawerBrand: { alignItems: "flex-start", marginBottom: 28 },
  drawerMascot: { width: 58, height: 58, resizeMode: "contain", marginBottom: 8 },
  drawerTitle: { color: "#F4F4F6", fontSize: 22, fontWeight: "600" },
  drawerVersion: { color: "#777780", fontSize: 12, marginTop: 3 },
  newConversation: {
    height: 54,
    justifyContent: "center",
    paddingHorizontal: 16,
    backgroundColor: "#202024",
    borderColor: "#36363D",
    borderWidth: 1,
    borderRadius: 15,
    marginBottom: 14,
  },
  newConversationText: { color: "#F2F2F4", fontSize: 16 },
  drawerItem: { paddingVertical: 17, paddingHorizontal: 8 },
  drawerItemText: { color: "#D3D3D9", fontSize: 16 },
  drawerBottom: { marginTop: "auto" },
  statusLabel: { color: "#696971", fontSize: 10, letterSpacing: 1.4, marginBottom: 10 },
  statusValue: { color: "#A8A8B0", fontSize: 14, marginBottom: 16 },
});
